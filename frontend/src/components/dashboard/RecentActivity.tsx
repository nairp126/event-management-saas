// src/components/dashboard/RecentActivity.tsx
import React from "react";
import { useQuery } from "@tanstack/react-query";
import { dashboardService } from "@/services/dashboardService";
import { formatRelativeTime } from "@/utils/format";
import {
  UserPlusIcon,
  CheckCircleIcon,
  CalendarDaysIcon,
  ExclamationTriangleIcon,
} from "@heroicons/react/24/outline";

interface Activity {
  id?: string;
  type: string;
  description: string;
  timestamp: string;
}

const getActivityIcon = (type: string) => {
  switch (type) {
    case "registration":
      return <UserPlusIcon className="h-5 w-5 text-blue-600" />;
    case "check_in":
      return <CheckCircleIcon className="h-5 w-5 text-green-600" />;
    case "event_created":
      return <CalendarDaysIcon className="h-5 w-5 text-purple-600" />;
    default:
      return <ExclamationTriangleIcon className="h-5 w-5 text-gray-600" />;
  }
};

export const RecentActivity: React.FC = () => {
  const { data: activities = [], isLoading } = useQuery<Activity[]>({
    queryKey: ["dashboard", "activity"],
    queryFn: () => dashboardService.getRecentActivity(10),
    refetchInterval: 30 * 1000, // Refetch every 30 seconds
  });

  if (isLoading) {
    return (
      <div className="space-y-3">
        {[...Array(5)].map((_, i) => (
          <div key={i} className="animate-pulse flex items-center space-x-3">
            <div className="h-10 w-10 bg-gray-200 rounded-full"></div>
            <div className="flex-1 space-y-2">
              <div className="h-4 bg-gray-200 rounded w-3/4"></div>
              <div className="h-3 bg-gray-200 rounded w-1/2"></div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (activities.length === 0) {
    return (
      <div className="text-center text-gray-500 py-8">
        <ExclamationTriangleIcon className="mx-auto h-12 w-12 text-gray-300" />
        <p className="mt-2">No recent activity</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {activities.map((activity, index) => (
        <div key={activity.id || index} className="flex items-start space-x-3">
          <div className="flex-shrink-0 mt-1">
            {getActivityIcon(activity.type)}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-gray-900">
              {activity.description}
            </p>
            <p className="text-xs text-gray-500">
              {formatRelativeTime(activity.timestamp)}
            </p>
          </div>
        </div>
      ))}
    </div>
  );
};
