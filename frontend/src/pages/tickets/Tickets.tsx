// src/pages/tickets/Tickets.tsx
import React, { useState } from "react";
import { useParams, Link } from "react-router-dom";
import {
  ArrowLeftIcon,
  TicketIcon,
  MagnifyingGlassIcon,
  FunnelIcon,
  PlusIcon,
  EnvelopeIcon,
  ArrowDownTrayIcon,
  QrCodeIcon,
  CheckCircleIcon,
  XCircleIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useEvent } from "@/hooks/useEvents";
import {
  useEventTickets,
  useEventTicketStats,
  useBulkGenerateTickets,
  useDeliverTickets,
  useExportTickets,
} from "@/hooks/useTickets";
import { showToast } from "@/components/ui/Toast";
import type { Ticket } from "@/types";

const Tickets: React.FC = () => {
  const { id: eventId } = useParams<{ id: string }>();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [page, setPage] = useState(0);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [showGenerateModal, setShowGenerateModal] = useState(false);
  const limit = 20;

  const { data: event } = useEvent(eventId!);
  const { data: ticketsData, isLoading, error, refetch } = useEventTickets(
    eventId!,
    {
      status: statusFilter || undefined,
      skip: page * limit,
      limit,
    }
  );
  const { data: ticketStats } = useEventTicketStats(eventId!);
  const bulkGenerate = useBulkGenerateTickets();
  const deliverTickets = useDeliverTickets();
  const exportTickets = useExportTickets();

  const handleGenerateAll = async () => {
    // This would generate tickets for all approved attendees without tickets
    try {
      await bulkGenerate.mutateAsync({
        event_id: eventId!,
        attendee_ids: [], // Empty means all eligible
        send_email: true,
      });
      refetch();
    } catch (error) {
      // Error handled by mutation
    }
  };

  const handleDeliver = async (method: "email" | "sms" | "download") => {
    if (selectedIds.length === 0) {
      showToast.error("Select tickets to deliver");
      return;
    }
    try {
      await deliverTickets.mutateAsync({
        ticket_ids: selectedIds,
        method,
      });
      setSelectedIds([]);
    } catch (error) {
      // Error handled by mutation
    }
  };

  const handleExport = async (format: "pdf" | "csv" | "xlsx") => {
    try {
      await exportTickets.mutateAsync({ eventId: eventId!, format });
    } catch (error) {
      // Error handled by mutation
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const toggleSelectAll = () => {
    if (!ticketsData?.items) return;
    if (selectedIds.length === ticketsData.items.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(ticketsData.items.map((t: Ticket) => t.id));
    }
  };

  const getStatusBadge = (status: string) => {
    const config: Record<string, { bg: string; text: string }> = {
      active: { bg: "bg-green-100", text: "text-green-800" },
      used: { bg: "bg-blue-100", text: "text-blue-800" },
      expired: { bg: "bg-gray-100", text: "text-gray-800" },
      cancelled: { bg: "bg-red-100", text: "text-red-800" },
      pending: { bg: "bg-yellow-100", text: "text-yellow-800" },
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
            <h1 className="text-3xl font-bold text-gray-900">Tickets</h1>
            <p className="text-gray-600 mt-1">{event?.title || "Loading..."}</p>
          </div>
        </div>
        <div className="flex space-x-2">
          <Button
            variant="outline"
            onClick={handleGenerateAll}
            disabled={bulkGenerate.isPending}
          >
            {bulkGenerate.isPending ? (
              <LoadingSpinner size="sm" className="mr-2" />
            ) : (
              <PlusIcon className="h-4 w-4 mr-2" />
            )}
            Generate All
          </Button>
          <Button variant="outline" onClick={() => handleExport("pdf")}>
            <ArrowDownTrayIcon className="h-4 w-4 mr-2" />
            Export PDF
          </Button>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-gray-900">
              {ticketStats?.total_tickets || 0}
            </p>
            <p className="text-sm text-gray-500">Total Tickets</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-green-600">
              {ticketStats?.active_tickets || 0}
            </p>
            <p className="text-sm text-gray-500">Active</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-blue-600">
              {ticketStats?.used_tickets || 0}
            </p>
            <p className="text-sm text-gray-500">Used</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-yellow-600">
              {ticketStats?.pending_delivery || 0}
            </p>
            <p className="text-sm text-gray-500">Pending</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 text-center">
            <p className="text-2xl font-bold text-purple-600">
              {ticketStats?.delivered_tickets || 0}
            </p>
            <p className="text-sm text-gray-500">Delivered</p>
          </CardContent>
        </Card>
      </div>

      {/* Search and Filters */}
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="relative flex-1">
          <MagnifyingGlassIcon className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search tickets..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(0);
          }}
          className="px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="used">Used</option>
          <option value="pending">Pending</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {/* Bulk Actions */}
      {selectedIds.length > 0 && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 flex items-center justify-between">
          <span className="text-blue-800 font-medium">
            {selectedIds.length} ticket(s) selected
          </span>
          <div className="flex space-x-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => handleDeliver("email")}
              disabled={deliverTickets.isPending}
            >
              <EnvelopeIcon className="h-4 w-4 mr-2" />
              Send Email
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

      {/* Tickets Table */}
      {isLoading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner size="lg" />
        </div>
      ) : error ? (
        <Card>
          <CardContent className="text-center py-12">
            <p className="text-red-500">Failed to load tickets</p>
            <Button variant="outline" className="mt-4" onClick={() => refetch()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : ticketsData?.items && ticketsData.items.length > 0 ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-4 py-3 text-left">
                    <input
                      type="checkbox"
                      checked={
                        ticketsData.items.length > 0 &&
                        selectedIds.length === ticketsData.items.length
                      }
                      onChange={toggleSelectAll}
                      className="h-4 w-4 text-blue-600 rounded focus:ring-blue-500"
                    />
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Ticket ID
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Attendee
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Type
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Status
                  </th>
                  <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">
                    Created
                  </th>
                  <th className="px-4 py-3 text-right text-sm font-medium text-gray-700">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {ticketsData.items.map((ticket: Ticket) => {
                  const statusConfig = getStatusBadge(ticket.status);
                  return (
                    <tr key={ticket.id} className="hover:bg-gray-50">
                      <td className="px-4 py-3">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(ticket.id)}
                          onChange={() => toggleSelect(ticket.id)}
                          className="h-4 w-4 text-blue-600 rounded focus:ring-blue-500"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center">
                          <TicketIcon className="h-5 w-5 text-gray-400 mr-2" />
                          <span className="font-mono text-sm text-gray-900">
                            {ticket.id.slice(0, 8)}...
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        {ticket.attendee ? (
                          <div>
                            <p className="font-medium text-gray-900">
                              {ticket.attendee.first_name} {ticket.attendee.last_name}
                            </p>
                            <p className="text-sm text-gray-500">
                              {ticket.attendee.email}
                            </p>
                          </div>
                        ) : (
                          <span className="text-gray-400">-</span>
                        )}
                      </td>
                      <td className="px-4 py-3 capitalize text-gray-600">
                        {ticket.ticket_type || "standard"}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center px-2 py-1 text-xs font-medium rounded-full ${statusConfig.bg} ${statusConfig.text}`}
                        >
                          {ticket.status === "active" && (
                            <CheckCircleIcon className="h-3 w-3 mr-1" />
                          )}
                          {ticket.status === "cancelled" && (
                            <XCircleIcon className="h-3 w-3 mr-1" />
                          )}
                          {ticket.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-500">
                        {new Date(ticket.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            handleDeliver("email")
                          }
                        >
                          <QrCodeIcon className="h-4 w-4" />
                        </Button>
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
            <TicketIcon className="mx-auto h-12 w-12 text-gray-300" />
            <h3 className="mt-4 text-lg font-medium text-gray-900">
              No tickets yet
            </h3>
            <p className="mt-2 text-gray-500">
              Generate tickets for approved attendees.
            </p>
            <Button className="mt-6" onClick={handleGenerateAll}>
              Generate Tickets
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Pagination */}
      {ticketsData && ticketsData.total > limit && (
        <div className="flex items-center justify-between">
          <div className="text-sm text-gray-500">
            Showing {page * limit + 1} to{" "}
            {Math.min((page + 1) * limit, ticketsData.total)} of{" "}
            {ticketsData.total} tickets
          </div>
          <div className="flex items-center space-x-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page === 0}
              onClick={() => setPage(page - 1)}
            >
              <ChevronLeftIcon className="h-4 w-4" />
            </Button>
            <span className="text-sm text-gray-700">
              Page {page + 1} of {Math.ceil(ticketsData.total / limit)}
            </span>
            <Button
              variant="outline"
              size="sm"
              disabled={(page + 1) * limit >= ticketsData.total}
              onClick={() => setPage(page + 1)}
            >
              <ChevronRightIcon className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Tickets;
