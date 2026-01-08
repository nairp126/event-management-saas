// src/pages/reports/Reports.tsx
import React, { useState } from "react";
import {
  ChartBarIcon,
  DocumentArrowDownIcon,
  CalendarDaysIcon,
  UserGroupIcon,
  QrCodeIcon,
  ArrowTrendingUpIcon,
  ClockIcon,
  FunnelIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useAuth } from "@/contexts/AuthContext";
import {
  useDashboardAnalytics,
  useReportsList,
  useEventAttendanceReport,
  useDownloadReport,
} from "@/hooks/useReports";
import { useEvents } from "@/hooks/useEvents";
import { showToast } from "@/components/ui/Toast";
import type { Event, TrendData, SearchParams } from "@/types";

type Period = "today" | "week" | "month" | "quarter" | "year";

const Reports: React.FC = () => {
  const { currentOrganization } = useAuth();
  const [period, setPeriod] = useState<Period>("month");
  const [selectedEventId, setSelectedEventId] = useState<string>("");
  const [showGenerateModal, setShowGenerateModal] = useState(false);

  const { data: analytics, isLoading: analyticsLoading } = useDashboardAnalytics(period);
  const { data: reportsData, isLoading: reportsLoading } = useReportsList();
  const { data: eventsData } = useEvents({ per_page: 50 } as SearchParams);
  const generateReport = useEventAttendanceReport();
  const downloadReport = useDownloadReport();

  const periodOptions: { value: Period; label: string }[] = [
    { value: "today", label: "Today" },
    { value: "week", label: "This Week" },
    { value: "month", label: "This Month" },
    { value: "quarter", label: "This Quarter" },
    { value: "year", label: "This Year" },
  ];

  const handleGenerateReport = async (eventId: string, format: "pdf" | "csv" | "xlsx") => {
    try {
      const result = await generateReport.mutateAsync({
        eventId,
        format,
        includeCharts: true,
        includeDetails: true,
      });
      showToast.success("Report generation started");
      setShowGenerateModal(false);
    } catch (error) {
      // Error handled by mutation
    }
  };

  const handleDownload = async (reportId: string) => {
    try {
      await downloadReport.mutateAsync({ reportId });
    } catch (error) {
      // Error handled by mutation
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Reports</h1>
          <p className="text-gray-600 mt-1">
            Analytics and reporting for your events
          </p>
        </div>
        <Button onClick={() => setShowGenerateModal(true)}>
          <DocumentArrowDownIcon className="h-4 w-4 mr-2" />
          Generate Report
        </Button>
      </div>

      {/* Period Selector */}
      <div className="flex items-center space-x-2">
        <span className="text-sm text-gray-500">Time period:</span>
        <div className="flex space-x-1">
          {periodOptions.map((option) => (
            <button
              key={option.value}
              onClick={() => setPeriod(option.value)}
              className={`px-3 py-1.5 text-sm font-medium rounded-lg transition-colors ${
                period === option.value
                  ? "bg-blue-600 text-white"
                  : "bg-gray-100 text-gray-700 hover:bg-gray-200"
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {/* Analytics Overview */}
      {analyticsLoading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner size="lg" />
        </div>
      ) : analytics ? (
        <>
          {/* Stats Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardContent className="p-6">
                <div className="flex items-center">
                  <div className="p-3 bg-blue-100 rounded-lg mr-4">
                    <CalendarDaysIcon className="h-6 w-6 text-blue-600" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Total Events</p>
                    <p className="text-2xl font-bold text-gray-900">
                      {analytics.events?.total || 0}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6">
                <div className="flex items-center">
                  <div className="p-3 bg-green-100 rounded-lg mr-4">
                    <UserGroupIcon className="h-6 w-6 text-green-600" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Total Attendees</p>
                    <p className="text-2xl font-bold text-gray-900">
                      {analytics.attendees?.total?.toLocaleString() || 0}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6">
                <div className="flex items-center">
                  <div className="p-3 bg-purple-100 rounded-lg mr-4">
                    <QrCodeIcon className="h-6 w-6 text-purple-600" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Check-in Rate</p>
                    <p className="text-2xl font-bold text-gray-900">
                      {(analytics.attendees?.check_in_rate || 0).toFixed(1)}%
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6">
                <div className="flex items-center">
                  <div className="p-3 bg-yellow-100 rounded-lg mr-4">
                    <ArrowTrendingUpIcon className="h-6 w-6 text-yellow-600" />
                  </div>
                  <div>
                    <p className="text-sm text-gray-500">Avg. Attendance</p>
                    <p className="text-2xl font-bold text-gray-900">
                      {(analytics.engagement?.average_attendance_rate || 0).toFixed(1)}%
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Trend Chart */}
          {analytics.trends && analytics.trends.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Activity Trends</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="h-64 flex items-end justify-between space-x-1">
                  {analytics.trends.map((trend: TrendData, index: number) => {
                    const maxRegistrations = Math.max(
                      ...analytics.trends.map((t: TrendData) => t.registrations || 0)
                    );
                    const registrationHeight =
                      maxRegistrations > 0
                        ? ((trend.registrations || 0) / maxRegistrations) * 100
                        : 0;
                    const checkInHeight =
                      maxRegistrations > 0
                        ? ((trend.check_ins || 0) / maxRegistrations) * 100
                        : 0;

                    return (
                      <div
                        key={index}
                        className="flex-1 flex flex-col items-center group"
                      >
                        <div
                          className="w-full flex flex-col justify-end h-48 space-y-1"
                          title={`${trend.date}: ${trend.registrations} registrations, ${trend.check_ins} check-ins`}
                        >
                          <div
                            className="w-full bg-blue-500 rounded-t transition-all group-hover:bg-blue-600"
                            style={{ height: `${Math.max(registrationHeight, 2)}%` }}
                          />
                          <div
                            className="w-full bg-green-500 rounded-t transition-all group-hover:bg-green-600"
                            style={{ height: `${Math.max(checkInHeight, 2)}%` }}
                          />
                        </div>
                        <p className="text-xs text-gray-400 mt-2 transform -rotate-45">
                          {new Date(trend.date).toLocaleDateString(undefined, {
                            month: "short",
                            day: "numeric",
                          })}
                        </p>
                      </div>
                    );
                  })}
                </div>
                <div className="flex items-center justify-center space-x-6 mt-4">
                  <div className="flex items-center">
                    <div className="w-3 h-3 bg-blue-500 rounded mr-2" />
                    <span className="text-sm text-gray-600">Registrations</span>
                  </div>
                  <div className="flex items-center">
                    <div className="w-3 h-3 bg-green-500 rounded mr-2" />
                    <span className="text-sm text-gray-600">Check-ins</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Additional Stats */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Event Breakdown</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <span className="text-gray-600">Active Events</span>
                    <span className="font-bold text-gray-900">
                      {analytics.events?.active || 0}
                    </span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-gray-600">Completed Events</span>
                    <span className="font-bold text-gray-900">
                      {analytics.events?.completed || 0}
                    </span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-gray-600">Upcoming Events</span>
                    <span className="font-bold text-gray-900">
                      {analytics.events?.upcoming || 0}
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Attendee Metrics</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <span className="text-gray-600">New Registrations</span>
                    <span className="font-bold text-gray-900">
                      {analytics.attendees?.new_this_period || 0}
                    </span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-gray-600">No-shows</span>
                    <span className="font-bold text-gray-900">
                      {analytics.attendees?.no_shows || 0}
                    </span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-gray-600">Repeat Attendees</span>
                    <span className="font-bold text-gray-900">
                      {(analytics.engagement?.repeat_attendee_rate || 0).toFixed(1)}%
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      ) : (
        <Card>
          <CardContent className="text-center py-12">
            <ChartBarIcon className="mx-auto h-12 w-12 text-gray-300" />
            <p className="mt-4 text-gray-500">No analytics data available</p>
          </CardContent>
        </Card>
      )}

      {/* Recent Reports */}
      <Card>
        <CardHeader>
          <CardTitle>Generated Reports</CardTitle>
        </CardHeader>
        <CardContent>
          {reportsLoading ? (
            <div className="flex justify-center py-8">
              <LoadingSpinner />
            </div>
          ) : reportsData?.items && reportsData.items.length > 0 ? (
            <div className="divide-y divide-gray-200">
              {reportsData.items.map((report) => (
                <div
                  key={report.id}
                  className="py-4 flex items-center justify-between"
                >
                  <div className="flex items-center">
                    <DocumentArrowDownIcon className="h-5 w-5 text-gray-400 mr-3" />
                    <div>
                      <p className="font-medium text-gray-900">
                        {report.title || `${report.type} Report`}
                      </p>
                      <p className="text-sm text-gray-500">
                        {new Date(report.created_at).toLocaleString()} •{" "}
                        {report.format.toUpperCase()}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center space-x-3">
                    <span
                      className={`px-2 py-1 text-xs font-medium rounded-full ${
                        report.status === "completed"
                          ? "bg-green-100 text-green-800"
                          : report.status === "failed"
                          ? "bg-red-100 text-red-800"
                          : "bg-yellow-100 text-yellow-800"
                      }`}
                    >
                      {report.status}
                    </span>
                    {report.status === "completed" && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleDownload(report.id)}
                        disabled={downloadReport.isPending}
                      >
                        Download
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-center py-8 text-gray-500">
              No reports generated yet
            </p>
          )}
        </CardContent>
      </Card>

      {/* Generate Report Modal */}
      {showGenerateModal && (
        <GenerateReportModal
          events={eventsData?.items || []}
          onClose={() => setShowGenerateModal(false)}
          onGenerate={handleGenerateReport}
          isGenerating={generateReport.isPending}
        />
      )}
    </div>
  );
};

// Generate Report Modal
interface GenerateReportModalProps {
  events: Event[];
  onClose: () => void;
  onGenerate: (eventId: string, format: "pdf" | "csv" | "xlsx") => void;
  isGenerating: boolean;
}

const GenerateReportModal: React.FC<GenerateReportModalProps> = ({ events, onClose, onGenerate, isGenerating }) => {
  const [selectedEvent, setSelectedEvent] = useState("");
  const [format, setFormat] = useState<"pdf" | "csv" | "xlsx">("pdf");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedEvent) {
      onGenerate(selectedEvent, format);
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-md w-full mx-4">
        <div className="p-6">
          <h2 className="text-xl font-bold text-gray-900 mb-4">Generate Report</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Select Event
              </label>
              <select
                value={selectedEvent}
                onChange={(e) => setSelectedEvent(e.target.value)}
                required
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="">Choose an event...</option>
                {events.map((event) => (
                  <option key={event.id} value={event.id}>
                    {event.title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Format
              </label>
              <div className="flex space-x-4">
                {(["pdf", "csv", "xlsx"] as const).map((f) => (
                  <label key={f} className="flex items-center">
                    <input
                      type="radio"
                      value={f}
                      checked={format === f}
                      onChange={() => setFormat(f)}
                      className="h-4 w-4 text-blue-600 focus:ring-blue-500"
                    />
                    <span className="ml-2 text-sm text-gray-700 uppercase">
                      {f}
                    </span>
                  </label>
                ))}
              </div>
            </div>
            <div className="flex justify-end space-x-3 pt-4">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" disabled={!selectedEvent || isGenerating}>
                {isGenerating ? (
                  <>
                    <LoadingSpinner size="sm" className="mr-2" />
                    Generating...
                  </>
                ) : (
                  "Generate Report"
                )}
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default Reports;
