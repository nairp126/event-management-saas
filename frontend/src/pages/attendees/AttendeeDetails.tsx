// src/pages/attendees/AttendeeDetails.tsx
import React, { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import {
  ArrowLeftIcon,
  EnvelopeIcon,
  PhoneIcon,
  CalendarDaysIcon,
  ClockIcon,
  CheckCircleIcon,
  XCircleIcon,
  QrCodeIcon,
  TrashIcon,
  ExclamationCircleIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useAttendee, useCheckInAttendee } from "@/hooks/useAttendees";
import { useEvent } from "@/hooks/useEvents";
import { useAttendeeHistory } from "@/hooks/useAttendance";
import { useTicketByAttendee } from "@/hooks/useTickets";
import { eventService } from "@/services/eventService";
import { showToast } from "@/components/ui/Toast";
import { AttendeeStatus, AttendanceRecord } from "@/types";

const AttendeeDetails: React.FC = () => {
  const { id: eventId, attendeeId } = useParams<{
    id: string;
    attendeeId: string;
  }>();
  const navigate = useNavigate();
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const { data: event } = useEvent(eventId!);
  const { data: attendee, isLoading, error, refetch } = useAttendee(
    eventId!,
    attendeeId!
  );
  const { data: attendanceHistory } = useAttendeeHistory(attendeeId!);
  const { data: ticket } = useTicketByAttendee(attendeeId!);
  const checkInMutation = useCheckInAttendee();

  const handleCheckIn = async () => {
    if (!attendee) return;
    try {
      await checkInMutation.mutateAsync({
        eventId: eventId!,
        attendeeId: attendee.id,
        data: { location: "Manual Check-in" },
      });
      refetch();
    } catch (error) {
      // Error handled by mutation
    }
  };

  const handleCheckOut = async () => {
    if (!attendee) return;
    setActionLoading("checkout");
    try {
      await eventService.checkOutAttendee(eventId!, attendee.id);
      showToast.success("Attendee checked out");
      refetch();
    } catch (error) {
      showToast.error("Failed to check out attendee");
    } finally {
      setActionLoading(null);
    }
  };

  const handleRemove = async () => {
    if (!attendee) return;
    if (!window.confirm("Are you sure you want to remove this attendee?")) {
      return;
    }
    setActionLoading("remove");
    try {
      await eventService.removeAttendee(eventId!, attendee.id);
      showToast.success("Attendee removed");
      navigate(`/events/${eventId}/attendees`);
    } catch (error) {
      showToast.error("Failed to remove attendee");
    } finally {
      setActionLoading(null);
    }
  };

  const getStatusBadge = (status: AttendeeStatus) => {
    const config: Record<string, { bg: string; text: string }> = {
      pending: { bg: "bg-yellow-100", text: "text-yellow-800" },
      approved: { bg: "bg-blue-100", text: "text-blue-800" },
      checked_in: { bg: "bg-green-100", text: "text-green-800" },
      checked_out: { bg: "bg-purple-100", text: "text-purple-800" },
      rejected: { bg: "bg-red-100", text: "text-red-800" },
      cancelled: { bg: "bg-gray-100", text: "text-gray-800" },
      no_show: { bg: "bg-orange-100", text: "text-orange-800" },
    };
    return config[status] || config.pending;
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (error || !attendee) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <ExclamationCircleIcon className="h-12 w-12 text-red-400 mb-4" />
        <h3 className="text-lg font-medium text-gray-900">Attendee not found</h3>
        <Button variant="outline" className="mt-4" asChild>
          <Link to={`/events/${eventId}/attendees`}>Back to Attendees</Link>
        </Button>
      </div>
    );
  }

  const statusConfig = getStatusBadge(attendee.status);

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-4">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/events/${eventId}/attendees`}>
              <ArrowLeftIcon className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-3xl font-bold text-gray-900">
                {attendee.first_name} {attendee.last_name}
              </h1>
              <span
                className={`px-3 py-1 text-sm font-medium rounded-full ${statusConfig.bg} ${statusConfig.text}`}
              >
                {attendee.status}
              </span>
            </div>
            <p className="text-gray-600 mt-1">{event?.title}</p>
          </div>
        </div>
        <div className="flex space-x-2">
          {attendee.status !== "checked_in" &&
            attendee.status !== "checked_out" &&
            attendee.status !== "cancelled" &&
            attendee.status !== "rejected" && (
              <Button
                onClick={handleCheckIn}
                disabled={checkInMutation.isPending}
              >
                {checkInMutation.isPending ? (
                  <LoadingSpinner size="sm" className="mr-2" />
                ) : (
                  <CheckCircleIcon className="h-4 w-4 mr-2" />
                )}
                Check In
              </Button>
            )}
          {attendee.status === "checked_in" && (
            <Button
              variant="outline"
              onClick={handleCheckOut}
              disabled={actionLoading === "checkout"}
            >
              {actionLoading === "checkout" ? (
                <LoadingSpinner size="sm" className="mr-2" />
              ) : (
                <XCircleIcon className="h-4 w-4 mr-2" />
              )}
              Check Out
            </Button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Attendee Info */}
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Attendee Information</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center">
                <EnvelopeIcon className="h-5 w-5 text-gray-400 mr-3" />
                <div>
                  <p className="text-sm text-gray-500">Email</p>
                  <a
                    href={`mailto:${attendee.email}`}
                    className="text-blue-600 hover:underline"
                  >
                    {attendee.email}
                  </a>
                </div>
              </div>

              {attendee.phone && (
                <div className="flex items-center">
                  <PhoneIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <div>
                    <p className="text-sm text-gray-500">Phone</p>
                    <a
                      href={`tel:${attendee.phone}`}
                      className="text-blue-600 hover:underline"
                    >
                      {attendee.phone}
                    </a>
                  </div>
                </div>
              )}

              <div className="flex items-center">
                <CalendarDaysIcon className="h-5 w-5 text-gray-400 mr-3" />
                <div>
                  <p className="text-sm text-gray-500">Registered</p>
                  <p className="text-gray-900">
                    {new Date(attendee.registered_at).toLocaleString()}
                  </p>
                </div>
              </div>

              {attendee.check_in_time && (
                <div className="flex items-center">
                  <ClockIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <div>
                    <p className="text-sm text-gray-500">Checked In</p>
                    <p className="text-gray-900">
                      {new Date(attendee.check_in_time).toLocaleString()}
                    </p>
                  </div>
                </div>
              )}

              {attendee.check_out_time && (
                <div className="flex items-center">
                  <ClockIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <div>
                    <p className="text-sm text-gray-500">Checked Out</p>
                    <p className="text-gray-900">
                      {new Date(attendee.check_out_time).toLocaleString()}
                    </p>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Attendance History */}
          {attendanceHistory && attendanceHistory.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Attendance History</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {attendanceHistory.map((record: AttendanceRecord, index: number) => (
                    <div
                      key={index}
                      className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0"
                    >
                      <div className="flex items-center">
                        {record.action_type === "check_in" ? (
                          <CheckCircleIcon className="h-5 w-5 text-green-500 mr-3" />
                        ) : (
                          <XCircleIcon className="h-5 w-5 text-purple-500 mr-3" />
                        )}
                        <div>
                          <p className="font-medium text-gray-900 capitalize">
                            {record.action_type.replace("_", " ")}
                          </p>
                          <p className="text-sm text-gray-500">
                            {record.location || "Unknown location"}
                          </p>
                        </div>
                      </div>
                      <p className="text-sm text-gray-500">
                        {new Date(record.timestamp).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          {/* Ticket Info */}
          {ticket && (
            <Card>
              <CardHeader>
                <CardTitle>Ticket</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="text-center">
                  <div className="bg-gray-100 p-4 rounded-lg mb-4">
                    <QrCodeIcon className="h-24 w-24 mx-auto text-gray-600" />
                  </div>
                  <p className="text-sm text-gray-500">Ticket ID</p>
                  <p className="font-mono text-sm text-gray-900 break-all">
                    {ticket.id}
                  </p>
                  <p className="text-sm text-gray-500 mt-2">Type</p>
                  <p className="font-medium text-gray-900 capitalize">
                    {ticket.ticket_type || "Standard"}
                  </p>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Actions */}
          <Card>
            <CardHeader>
              <CardTitle>Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Button
                variant="outline"
                className="w-full justify-start text-red-600 hover:bg-red-50"
                onClick={handleRemove}
                disabled={actionLoading === "remove"}
              >
                {actionLoading === "remove" ? (
                  <LoadingSpinner size="sm" className="mr-2" />
                ) : (
                  <TrashIcon className="h-4 w-4 mr-2" />
                )}
                Remove Attendee
              </Button>
            </CardContent>
          </Card>

          {/* Custom Fields */}
          {attendee.custom_fields && Object.keys(attendee.custom_fields).length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Additional Info</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  {Object.entries(attendee.custom_fields).map(([key, value]) => (
                    <div key={key} className="flex justify-between">
                      <span className="text-sm text-gray-500 capitalize">
                        {key.replace(/_/g, " ")}
                      </span>
                      <span className="text-sm font-medium text-gray-900">
                        {String(value)}
                      </span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};

export default AttendeeDetails;
