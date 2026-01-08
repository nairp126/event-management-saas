// src/components/dashboard/UpcomingEvents.tsx
import React from "react";
import { Link } from "react-router-dom";
import { useEvents } from "@/hooks/useEvents";
import { formatDate, formatDateTime } from "@/utils/format";
import type { Event } from "@/types";
import {
  CalendarDaysIcon,
  MapPinIcon,
  UserGroupIcon,
  ArrowRightIcon,
} from "@heroicons/react/24/outline";
import { Button } from "@/components/ui/Button";

export const UpcomingEvents: React.FC = () => {
  const { data: eventsData, isLoading } = useEvents({
    status: ["published", "active"],
    per_page: 5,
    sort_by: "start_datetime",
    sort_order: "asc",
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        {[...Array(3)].map((_, i) => (
          <div
            key={i}
            className="animate-pulse p-4 border border-gray-200 rounded-lg"
          >
            <div className="flex items-center space-x-4">
              <div className="h-16 w-16 bg-gray-200 rounded-lg"></div>
              <div className="flex-1 space-y-2">
                <div className="h-5 bg-gray-200 rounded w-2/3"></div>
                <div className="h-4 bg-gray-200 rounded w-1/2"></div>
                <div className="h-4 bg-gray-200 rounded w-1/3"></div>
              </div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  const events = eventsData?.items || [];

  if (events.length === 0) {
    return (
      <div className="text-center py-8">
        <CalendarDaysIcon className="mx-auto h-12 w-12 text-gray-300" />
        <p className="mt-4 text-gray-500">No upcoming events</p>
        <Button className="mt-4" asChild>
          <Link to="/events/new">Create your first event</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {events.map((event: Event) => (
        <div
          key={event.id}
          className="p-4 border border-gray-200 rounded-lg hover:border-gray-300 transition-colors"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="flex-shrink-0">
                <div className="h-16 w-16 bg-primary-100 rounded-lg flex items-center justify-center">
                  <CalendarDaysIcon className="h-8 w-8 text-primary-600" />
                </div>
              </div>
              <div>
                <h4 className="text-lg font-medium text-gray-900">
                  {event.title}
                </h4>
                <div className="flex items-center space-x-4 text-sm text-gray-500 mt-1">
                  <span className="flex items-center">
                    <CalendarDaysIcon className="h-4 w-4 mr-1" />
                    {formatDateTime(event.start_datetime)}
                  </span>
                  {event.location && !event.location.is_virtual && (
                    <span className="flex items-center">
                      <MapPinIcon className="h-4 w-4 mr-1" />
                      {event.location.name || "In-person"}
                    </span>
                  )}
                  <span className="flex items-center">
                    <UserGroupIcon className="h-4 w-4 mr-1" />
                    {event.attendees_count || 0} registered
                  </span>
                </div>
              </div>
            </div>
            <Button variant="ghost" size="sm" asChild>
              <Link to={`/events/${event.id}`}>
                View
                <ArrowRightIcon className="h-4 w-4 ml-1" />
              </Link>
            </Button>
          </div>
        </div>
      ))}
    </div>
  );
};
