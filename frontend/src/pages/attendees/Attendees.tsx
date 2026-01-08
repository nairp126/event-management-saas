// src/pages/attendees/Attendees.tsx
import React, { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import {
  ArrowLeftIcon,
  MagnifyingGlassIcon,
  FunnelIcon,
  PlusIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  UserGroupIcon,
  CheckCircleIcon,
  XCircleIcon,
  ClockIcon,
  ArrowDownTrayIcon,
  ArrowUpTrayIcon,
  QrCodeIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useEvent } from "@/hooks/useEvents";
import { useAttendees, useCheckInAttendee, useBulkCheckIn } from "@/hooks/useAttendees";
import { eventService } from "@/services/eventService";
import { showToast } from "@/components/ui/Toast";
import { Attendee, AttendeeStatus } from "@/types";

const Attendees: React.FC = () => {
  const { id: eventId } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<AttendeeStatus | "">("");
  const [page, setPage] = useState(1);
  const [showFilters, setShowFilters] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [showAddModal, setShowAddModal] = useState(false);
  const perPage = 20;

  const { data: event } = useEvent(eventId!);
  const { data: attendeesData, isLoading, error, refetch } = useAttendees(eventId!, {
    q: search || undefined,
    status: statusFilter ? [statusFilter] : undefined,
    page,
    per_page: perPage,
  });

  const checkInMutation = useCheckInAttendee();
  const bulkCheckInMutation = useBulkCheckIn();

  const handleCheckIn = async (attendeeId: string) => {
    try {
      await checkInMutation.mutateAsync({
        eventId: eventId!,
        attendeeId,
        data: { location: "Main Entrance" },
      });
    } catch (error) {
      // Error handled by mutation
    }
  };

  const handleBulkCheckIn = async () => {
    if (selectedIds.length === 0) {
      showToast.error("Select attendees to check in");
      return;
    }
    try {
      await bulkCheckInMutation.mutateAsync({
        eventId: eventId!,
        data: { attendee_ids: selectedIds },
      });
      setSelectedIds([]);
    } catch (error) {
      // Error handled by mutation
    }
  };

  const handleExport = async (format: "csv" | "xlsx") => {
    try {
      await eventService.exportAttendees(eventId!, {
        format,
        fields: ["first_name", "last_name", "email", "phone", "status", "registered_at"],
      });
      showToast.success("Export started");
    } catch (error) {
      showToast.error("Failed to export attendees");
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const toggleSelectAll = () => {
    if (!attendeesData?.items) return;
    if (selectedIds.length === attendeesData.items.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(attendeesData.items.map((a: Attendee) => a.id));
    }
  };

  const getStatusBadge = (status: AttendeeStatus) => {
    const config: Record<string, { bg: string; text: string; icon: React.ComponentType<{ className?: string }> | null }> = {
      pending: { bg: "bg-yellow-100", text: "text-yellow-800", icon: ClockIcon },
      approved: { bg: "bg-blue-100", text: "text-blue-800", icon: CheckCircleIcon },
      checked_in: { bg: "bg-green-100", text: "text-green-800", icon: CheckCircleIcon },
      checked_out: { bg: "bg-purple-100", text: "text-purple-800", icon: null },
      rejected: { bg: "bg-red-100", text: "text-red-800", icon: XCircleIcon },
      cancelled: { bg: "bg-gray-100", text: "text-gray-800", icon: XCircleIcon },
      no_show: { bg: "bg-orange-100", text: "text-orange-800", icon: null },
    };
    return config[status] || config.pending;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-4">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/events/${eventId}`}>
              <ArrowLeftIcon className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Attendees</h1>
            <p className="text-gray-600 mt-1">
              {event?.title || "Loading..."}
            </p>
          </div>
        </div>
        <div className="flex space-x-2">
          <Button variant="outline" onClick={() => setShowAddModal(true)}>
            <PlusIcon className="h-4 w-4 mr-2" />
            Add Attendee
          </Button>
          <Button variant="outline" asChild>
            <Link to="/scanner">
              <QrCodeIcon className="h-4 w-4 mr-2" />
              Scanner
            </Link>
          </Button>
        </div>
      </div>

      {/* Stats Row */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-gray-900">
              {attendeesData?.total || 0}
            </p>
            <p className="text-sm text-gray-500">Total</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-green-600">
              {attendeesData?.items?.filter((a: Attendee) => a.status === "checked_in").length || 0}
            </p>
            <p className="text-sm text-gray-500">Checked In</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-blue-600">
              {attendeesData?.items?.filter((a: Attendee) => a.status === "approved").length || 0}
            </p>
            <p className="text-sm text-gray-500">Approved</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-yellow-600">
              {attendeesData?.items?.filter((a: Attendee) => a.status === "pending").length || 0}
            </p>
            <p className="text-sm text-gray-500">Pending</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-red-600">
              {attendeesData?.items?.filter((a: Attendee) => a.status === "no_show" || a.status === "cancelled").length || 0}
            </p>
            <p className="text-sm text-gray-500">No Show</p>
          </CardContent>
        </Card>
      </div>

      {/* Search and Actions */}
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="relative flex-1">
          <MagnifyingGlassIcon className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by name or email..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          />
        </div>
        <Button
          variant="outline"
          onClick={() => setShowFilters(!showFilters)}
          className={showFilters ? "bg-gray-100" : ""}
        >
          <FunnelIcon className="h-4 w-4 mr-2" />
          Filters
        </Button>
        <div className="flex space-x-2">
          <Button variant="outline" onClick={() => handleExport("csv")}>
            <ArrowDownTrayIcon className="h-4 w-4 mr-2" />
            Export CSV
          </Button>
        </div>
      </div>

      {/* Filters */}
      {showFilters && (
        <Card>
          <CardContent className="p-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Status
                </label>
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value as AttendeeStatus | "");
                    setPage(1);
                  }}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value="">All Statuses</option>
                  <option value="pending">Pending</option>
                  <option value="approved">Approved</option>
                  <option value="checked_in">Checked In</option>
                  <option value="checked_out">Checked Out</option>
                  <option value="rejected">Rejected</option>
                  <option value="cancelled">Cancelled</option>
                  <option value="no_show">No Show</option>
                </select>
              </div>
              <div className="flex items-end">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setStatusFilter("");
                    setSearch("");
                    setPage(1);
                  }}
                >
                  Clear Filters
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Bulk Actions */}
      {selectedIds.length > 0 && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 flex items-center justify-between">
          <span className="text-blue-800 font-medium">
            {selectedIds.length} attendee(s) selected
          </span>
          <div className="flex space-x-2">
            <Button
              size="sm"
              onClick={handleBulkCheckIn}
              disabled={bulkCheckInMutation.isPending}
            >
              {bulkCheckInMutation.isPending ? (
                <LoadingSpinner size="sm" className="mr-2" />
              ) : (
                <CheckCircleIcon className="h-4 w-4 mr-2" />
              )}
              Check In Selected
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setSelectedIds([])}
            >
              Clear Selection
            </Button>
          </div>
        </div>
      )}

      {/* Attendees Table */}
      {isLoading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner size="lg" />
        </div>
      ) : error ? (
        <Card>
          <CardContent className="text-center py-12">
            <p className="text-red-500">Failed to load attendees</p>
            <Button variant="outline" className="mt-4" onClick={() => refetch()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : attendeesData?.items && attendeesData.items.length > 0 ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-4 py-3 text-left">
                    <input
                      type="checkbox"
                      checked={
                        attendeesData.items.length > 0 &&
                        selectedIds.length === attendeesData.items.length
                      }
                      onChange={toggleSelectAll}
                      className="h-4 w-4 text-blue-600 rounded focus:ring-blue-500"
                    />
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Attendee
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Email
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Status
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Registered
                  </th>
                  <th className="px-4 py-3 text-right text-sm font-medium text-gray-700">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {attendeesData.items.map((attendee: Attendee) => {
                  const statusConfig = getStatusBadge(attendee.status);
                  return (
                    <tr
                      key={attendee.id}
                      className="hover:bg-gray-50 cursor-pointer"
                      onClick={() => navigate(`/events/${eventId}/attendees/${attendee.id}`)}
                    >
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(attendee.id)}
                          onChange={() => toggleSelect(attendee.id)}
                          className="h-4 w-4 text-blue-600 rounded focus:ring-blue-500"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center">
                          <div className="h-8 w-8 bg-gray-200 rounded-full flex items-center justify-center mr-3">
                            <span className="text-sm font-medium text-gray-600">
                              {attendee.first_name?.[0]}
                              {attendee.last_name?.[0]}
                            </span>
                          </div>
                          <span className="font-medium text-gray-900">
                            {attendee.first_name} {attendee.last_name}
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-gray-600">{attendee.email}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center px-2 py-1 text-xs font-medium rounded-full ${statusConfig.bg} ${statusConfig.text}`}
                        >
                          {statusConfig.icon && (
                            <statusConfig.icon className="h-3 w-3 mr-1" />
                          )}
                          {attendee.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-gray-500 text-sm">
                        {new Date(attendee.registered_at).toLocaleDateString()}
                      </td>
                      <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                        {attendee.status !== "checked_in" &&
                          attendee.status !== "checked_out" &&
                          attendee.status !== "cancelled" &&
                          attendee.status !== "rejected" && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => handleCheckIn(attendee.id)}
                              disabled={checkInMutation.isPending}
                            >
                              Check In
                            </Button>
                          )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <Card>
          <CardContent className="text-center py-12">
            <UserGroupIcon className="mx-auto h-12 w-12 text-gray-300" />
            <h3 className="mt-4 text-lg font-medium text-gray-900">
              {search || statusFilter ? "No attendees found" : "No attendees yet"}
            </h3>
            <p className="mt-2 text-gray-500">
              {search || statusFilter
                ? "Try adjusting your filters."
                : "Attendees will appear here when they register."}
            </p>
          </CardContent>
        </Card>
      )}

      {/* Pagination */}
      {attendeesData && attendeesData.pages > 1 && (
        <div className="flex items-center justify-between">
          <div className="text-sm text-gray-500">
            Showing {(page - 1) * perPage + 1} to{" "}
            {Math.min(page * perPage, attendeesData.total)} of {attendeesData.total}{" "}
            attendees
          </div>
          <div className="flex items-center space-x-2">
            <Button
              variant="outline"
              size="sm"
              disabled={!attendeesData.has_prev}
              onClick={() => setPage(page - 1)}
            >
              <ChevronLeftIcon className="h-4 w-4" />
            </Button>
            <span className="text-sm text-gray-700">
              Page {page} of {attendeesData.pages}
            </span>
            <Button
              variant="outline"
              size="sm"
              disabled={!attendeesData.has_next}
              onClick={() => setPage(page + 1)}
            >
              <ChevronRightIcon className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}

      {/* Add Attendee Modal - Simplified */}
      {showAddModal && (
        <AddAttendeeModal
          eventId={eventId!}
          onClose={() => setShowAddModal(false)}
          onSuccess={() => {
            setShowAddModal(false);
            refetch();
          }}
        />
      )}
    </div>
  );
};

// Add Attendee Modal Component
const AddAttendeeModal: React.FC<{
  eventId: string;
  onClose: () => void;
  onSuccess: () => void;
}> = ({ eventId, onClose, onSuccess }) => {
  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await eventService.addAttendee(eventId, formData);
      showToast.success("Attendee added successfully!");
      onSuccess();
    } catch (error) {
      showToast.error("Failed to add attendee");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-md w-full mx-4">
        <div className="p-6">
          <h2 className="text-xl font-bold text-gray-900 mb-4">Add Attendee</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  First Name *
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
                  Last Name *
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
                Email *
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
                Phone
              </label>
              <input
                type="tel"
                value={formData.phone}
                onChange={(e) =>
                  setFormData({ ...formData, phone: e.target.value })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
            <div className="flex justify-end space-x-3 pt-4">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <LoadingSpinner size="sm" className="mr-2" />
                    Adding...
                  </>
                ) : (
                  "Add Attendee"
                )}
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default Attendees;
