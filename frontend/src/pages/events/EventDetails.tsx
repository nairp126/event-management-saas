// src/pages/events/EventDetails.tsx
import React, { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import {
  ArrowLeftIcon,
  CalendarDaysIcon,
  MapPinIcon,
  UserGroupIcon,
  ClockIcon,
  PencilIcon,
  PlayIcon,
  XMarkIcon,
  DocumentDuplicateIcon,
  QrCodeIcon,
  ChartBarIcon,
  ExclamationCircleIcon,
  CheckCircleIcon,
  LinkIcon,
  TicketIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useEvent } from "@/hooks/useEvents";
import { useAttendees } from "@/hooks/useAttendees";
import { useAttendanceStats } from "@/hooks/useAttendance";
import { eventService } from "@/services/eventService";
import { showToast } from "@/components/ui/Toast";
import { Event, EventStatus, Attendee, SearchParams } from "@/types";
import type { ComponentType, SVGProps } from "react";

const EventDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const { data: event, isLoading, error, refetch } = useEvent(id!);
  const { data: attendeesData } = useAttendees(id!, { per_page: 5 } as SearchParams);
  const { data: attendanceStats } = useAttendanceStats(id!);

  const handlePublish = async () => {
    if (!event) return;
    setActionLoading("publish");
    try {
      await eventService.publishEvent(event.id);
      showToast.success("Event published successfully!");
      refetch();
    } catch (error) {
      showToast.error("Failed to publish event");
    } finally {
      setActionLoading(null);
    }
  };

  const handleCancel = async () => {
    if (!event) return;
    const reason = window.prompt("Enter cancellation reason:");
    if (!reason) return;

    setActionLoading("cancel");
    try {
      await eventService.cancelEvent(event.id, reason);
      showToast.success("Event cancelled");
      refetch();
    } catch (error) {
      showToast.error("Failed to cancel event");
    } finally {
      setActionLoading(null);
    }
  };

  const handleDuplicate = async () => {
    if (!event) return;
    const newTitle = window.prompt("Enter title for duplicated event:", `${event.title} (Copy)`);
    if (!newTitle) return;

    setActionLoading("duplicate");
    try {
      const startDate = new Date();
      startDate.setDate(startDate.getDate() + 7);
      const endDate = new Date(startDate);
      endDate.setHours(endDate.getHours() + 2);

      const newEvent = await eventService.duplicateEvent(event.id, {
        title: newTitle,
        start_datetime: startDate.toISOString(),
        end_datetime: endDate.toISOString(),
      });
      showToast.success("Event duplicated successfully!");
      navigate(`/events/${newEvent.id}`);
    } catch (error) {
      showToast.error("Failed to duplicate event");
    } finally {
      setActionLoading(null);
    }
  };

  const copyPublicLink = () => {
    if (!event) return;
    const link = `${window.location.origin}/events/${event.slug}`;
    navigator.clipboard.writeText(link);
    showToast.success("Link copied to clipboard!");
  };

  const formatDateTime = (dateString: string) => {
    return new Date(dateString).toLocaleDateString(undefined, {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  };

  const getStatusBadge = (status: EventStatus) => {
    const config: Record<EventStatus, { bg: string; text: string; icon: ComponentType<SVGProps<SVGSVGElement>> | null }> = {
      draft: { bg: "bg-gray-100", text: "text-gray-800", icon: null },
      published: { bg: "bg-blue-100", text: "text-blue-800", icon: null },
      active: { bg: "bg-green-100", text: "text-green-800", icon: CheckCircleIcon },
      completed: { bg: "bg-purple-100", text: "text-purple-800", icon: null },
      cancelled: { bg: "bg-red-100", text: "text-red-800", icon: XMarkIcon },
    };
    return config[status] || config.draft;
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (error || !event) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <ExclamationCircleIcon className="h-12 w-12 text-red-400 mb-4" />
        <h3 className="text-lg font-medium text-gray-900">Event not found</h3>
        <Button variant="outline" className="mt-4" asChild>
          <Link to="/events">Back to Events</Link>
        </Button>
      </div>
    );
  }

  const statusConfig = getStatusBadge(event.status);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-4">
          <Button variant="outline" size="sm" asChild>
            <Link to="/events">
              <ArrowLeftIcon className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-3xl font-bold text-gray-900">{event.title}</h1>
              <span
                className={`px-3 py-1 text-sm font-medium rounded-full ${statusConfig.bg} ${statusConfig.text}`}
              >
                {event.status}
              </span>
            </div>
            <p className="text-gray-600 mt-1">
              {event.event_type.charAt(0).toUpperCase() + event.event_type.slice(1)}
              {event.is_public && " • Public Event"}
            </p>
          </div>
        </div>
        <div className="flex space-x-2">
          {event.is_public && (
            <Button variant="outline" onClick={copyPublicLink}>
              <LinkIcon className="h-4 w-4 mr-2" />
              Copy Link
            </Button>
          )}
          <Button variant="outline" asChild>
            <Link to={`/events/${id}/edit`}>
              <PencilIcon className="h-4 w-4 mr-2" />
              Edit
            </Link>
          </Button>
          {event.status === "draft" && (
            <Button onClick={handlePublish} disabled={actionLoading === "publish"}>
              {actionLoading === "publish" ? (
                <LoadingSpinner size="sm" className="mr-2" />
              ) : (
                <PlayIcon className="h-4 w-4 mr-2" />
              )}
              Publish
            </Button>
          )}
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center">
              <div className="p-2 bg-blue-50 rounded-lg mr-3">
                <UserGroupIcon className="h-5 w-5 text-blue-600" />
              </div>
              <div>
                <p className="text-sm text-gray-500">Registered</p>
                <p className="text-xl font-bold text-gray-900">
                  {event.attendees_count || 0}
                  {event.capacity && (
                    <span className="text-sm font-normal text-gray-500">
                      {" "}
                      / {event.capacity}
                    </span>
                  )}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center">
              <div className="p-2 bg-green-50 rounded-lg mr-3">
                <QrCodeIcon className="h-5 w-5 text-green-600" />
              </div>
              <div>
                <p className="text-sm text-gray-500">Checked In</p>
                <p className="text-xl font-bold text-gray-900">
                  {attendanceStats?.total_checked_in || event.checked_in_count || 0}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center">
              <div className="p-2 bg-purple-50 rounded-lg mr-3">
                <ChartBarIcon className="h-5 w-5 text-purple-600" />
              </div>
              <div>
                <p className="text-sm text-gray-500">Attendance Rate</p>
                <p className="text-xl font-bold text-gray-900">
                  {attendanceStats?.attendance_rate
                    ? `${attendanceStats.attendance_rate.toFixed(1)}%`
                    : "0%"}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center">
              <div className="p-2 bg-yellow-50 rounded-lg mr-3">
                <ClockIcon className="h-5 w-5 text-yellow-600" />
              </div>
              <div>
                <p className="text-sm text-gray-500">Currently Present</p>
                <p className="text-xl font-bold text-gray-900">
                  {attendanceStats?.currently_present || 0}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Event Details */}
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Event Details</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-start">
                <CalendarDaysIcon className="h-5 w-5 text-gray-400 mr-3 mt-0.5" />
                <div>
                  <p className="font-medium text-gray-900">Date & Time</p>
                  <p className="text-gray-600">{formatDateTime(event.start_datetime)}</p>
                  <p className="text-gray-500 text-sm">
                    to {formatDateTime(event.end_datetime)}
                  </p>
                </div>
              </div>

              <div className="flex items-start">
                <MapPinIcon className="h-5 w-5 text-gray-400 mr-3 mt-0.5" />
                <div>
                  <p className="font-medium text-gray-900">Location</p>
                  {event.location?.is_virtual ? (
                    <div>
                      <p className="text-gray-600">Virtual Event</p>
                      {event.location.virtual_url && (
                        <a
                          href={event.location.virtual_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-blue-600 hover:underline text-sm"
                        >
                          Join Link
                        </a>
                      )}
                    </div>
                  ) : (
                    <p className="text-gray-600">
                      {event.location?.name || "Location TBD"}
                      {event.location?.city && `, ${event.location.city}`}
                    </p>
                  )}
                </div>
              </div>

              {event.description && (
                <div className="pt-4 border-t border-gray-100">
                  <p className="font-medium text-gray-900 mb-2">Description</p>
                  <p className="text-gray-600 whitespace-pre-wrap">{event.description}</p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Recent Attendees */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Recent Registrations</CardTitle>
                <Button variant="outline" size="sm" asChild>
                  <Link to={`/events/${id}/attendees`}>View All</Link>
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              {attendeesData?.items && attendeesData.items.length > 0 ? (
                <div className="space-y-3">
                  {attendeesData.items.map((attendee: Attendee) => (
                    <div
                      key={attendee.id}
                      className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0"
                    >
                      <div className="flex items-center">
                        <div className="h-8 w-8 bg-gray-200 rounded-full flex items-center justify-center mr-3">
                          <span className="text-sm font-medium text-gray-600">
                            {attendee.first_name?.[0]}
                            {attendee.last_name?.[0]}
                          </span>
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">
                            {attendee.first_name} {attendee.last_name}
                          </p>
                          <p className="text-sm text-gray-500">{attendee.email}</p>
                        </div>
                      </div>
                      <span
                        className={`px-2 py-1 text-xs font-medium rounded-full ${
                          attendee.status === "checked_in"
                            ? "bg-green-100 text-green-800"
                            : attendee.status === "approved"
                            ? "bg-blue-100 text-blue-800"
                            : "bg-gray-100 text-gray-800"
                        }`}
                      >
                        {attendee.status}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-center text-gray-500 py-4">No registrations yet</p>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          {/* Quick Actions */}
          <Card>
            <CardHeader>
              <CardTitle>Quick Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Button variant="outline" className="w-full justify-start" asChild>
                <Link to={`/events/${id}/attendees`}>
                  <UserGroupIcon className="h-4 w-4 mr-2" />
                  Manage Attendees
                </Link>
              </Button>
              <Button variant="outline" className="w-full justify-start" asChild>
                <Link to={`/events/${id}/tickets`}>
                  <TicketIcon className="h-4 w-4 mr-2" />
                  Manage Tickets
                </Link>
              </Button>
              <Button variant="outline" className="w-full justify-start" asChild>
                <Link to="/scanner">
                  <QrCodeIcon className="h-4 w-4 mr-2" />
                  Scan QR Codes
                </Link>
              </Button>
              <Button
                variant="outline"
                className="w-full justify-start"
                onClick={handleDuplicate}
                disabled={actionLoading === "duplicate"}
              >
                {actionLoading === "duplicate" ? (
                  <LoadingSpinner size="sm" className="mr-2" />
                ) : (
                  <DocumentDuplicateIcon className="h-4 w-4 mr-2" />
                )}
                Duplicate Event
              </Button>
              {event.status !== "cancelled" && event.status !== "completed" && (
                <Button
                  variant="outline"
                  className="w-full justify-start text-red-600 hover:bg-red-50"
                  onClick={handleCancel}
                  disabled={actionLoading === "cancel"}
                >
                  {actionLoading === "cancel" ? (
                    <LoadingSpinner size="sm" className="mr-2" />
                  ) : (
                    <XMarkIcon className="h-4 w-4 mr-2" />
                  )}
                  Cancel Event
                </Button>
              )}
            </CardContent>
          </Card>

          {/* Event Settings Summary */}
          <Card>
            <CardHeader>
              <CardTitle>Settings</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Registration</span>
                <span className="font-medium">
                  {event.registration_required ? "Required" : "Open"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Approval</span>
                <span className="font-medium">
                  {event.approval_required ? "Required" : "Auto-approve"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Guests</span>
                <span className="font-medium">
                  {event.allow_guests ? "Allowed" : "Not allowed"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Visibility</span>
                <span className="font-medium">
                  {event.is_public ? "Public" : "Private"}
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default EventDetails;
