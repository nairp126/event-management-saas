// src/pages/dashboard/Dashboard.tsx
import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  CalendarDaysIcon,
  UserGroupIcon,
  QrCodeIcon,
  ChartBarIcon,
  PlusIcon,
  ArrowUpIcon,
  ArrowDownIcon,
  ClockIcon,
  ExclamationCircleIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useAuth } from "@/contexts/AuthContext";
import { useDashboardStats } from "@/hooks/useDashboardStats";
import { useEvents } from "@/hooks/useEvents";
import type { Event, TrendData, SearchParams } from "@/types";

type Period = "today" | "week" | "month" | "quarter" | "year";

const Dashboard: React.FC = () => {
  const { user, currentOrganization } = useAuth();
  const [period, setPeriod] = useState<Period>("month");

  // Fetch real dashboard stats from API
  const {
    data: stats,
    isLoading: statsLoading,
    error: statsError,
  } = useDashboardStats(currentOrganization?.id, period);

  // Fetch upcoming events
  const {
    data: upcomingEvents,
    isLoading: eventsLoading,
  } = useEvents({ upcoming_only: true, per_page: 5 } as SearchParams);

  const statCards = [
    {
      title: "Total Events",
      value: stats?.events?.total ?? 0,
      change: stats?.trends?.[0]?.events
        ? ((stats.events.total - stats.trends[0].events) /
            (stats.trends[0].events || 1)) *
          100
        : 0,
      changeType:
        (stats?.events?.total ?? 0) >= (stats?.trends?.[0]?.events ?? 0)
          ? ("positive" as const)
          : ("negative" as const),
      icon: CalendarDaysIcon,
      href: "/events",
    },
    {
      title: "Total Attendees",
      value: stats?.attendees?.total ?? 0,
      change: stats?.attendees?.new_this_period
        ? (stats.attendees.new_this_period / (stats.attendees.total || 1)) * 100
        : 0,
      changeType: "positive" as const,
      icon: UserGroupIcon,
      href: "/events",
    },
    {
      title: "Check-in Rate",
      value: `${(stats?.attendees?.check_in_rate ?? 0).toFixed(1)}%`,
      change:
        (stats?.engagement?.average_attendance_rate ?? 0) -
        (stats?.attendees?.check_in_rate ?? 0),
      changeType:
        (stats?.attendees?.check_in_rate ?? 0) >= 80
          ? ("positive" as const)
          : ("negative" as const),
      icon: QrCodeIcon,
      href: "/scanner",
    },
    {
      title: "Active Events",
      value: stats?.events?.active ?? 0,
      change: stats?.events?.upcoming ?? 0,
      changeType: "positive" as const,
      icon: ChartBarIcon,
      href: "/reports",
      subtitle: `${stats?.events?.upcoming ?? 0} upcoming`,
    },
  ];

  const periodOptions: { value: Period; label: string }[] = [
    { value: "today", label: "Today" },
    { value: "week", label: "This Week" },
    { value: "month", label: "This Month" },
    { value: "quarter", label: "This Quarter" },
    { value: "year", label: "This Year" },
  ];

  if (statsLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (statsError) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <ExclamationCircleIcon className="h-12 w-12 text-red-400 mb-4" />
        <h3 className="text-lg font-medium text-gray-900">
          Failed to load dashboard
        </h3>
        <p className="text-gray-500 mt-2">
          Please try refreshing the page or contact support.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-600 mt-1">
            Welcome back, {user?.first_name}! Here's what's happening with{" "}
            {currentOrganization?.name || "your organization"}.
          </p>
        </div>
        <div className="flex space-x-3">
          <Button variant="outline" asChild>
            <Link to="/scanner">
              <QrCodeIcon className="h-4 w-4 mr-2" />
              Scan QR Code
            </Link>
          </Button>
          <Button asChild>
            <Link to="/events/new">
              <PlusIcon className="h-4 w-4 mr-2" />
              Create Event
            </Link>
          </Button>
        </div>
      </div>

      {/* Period Selector */}
      <div className="flex items-center space-x-2">
        <span className="text-sm text-gray-500">Showing data for:</span>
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

      {/* Stats Cards */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((stat) => (
          <Link key={stat.title} to={stat.href}>
            <Card className="hover:shadow-md transition-shadow cursor-pointer">
              <CardContent className="p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600">
                      {stat.title}
                    </p>
                    <p className="text-3xl font-bold text-gray-900 mt-2">
                      {stat.value}
                    </p>
                    <div className="flex items-center mt-2">
                      {typeof stat.change === "number" && (
                        <>
                          {stat.changeType === "positive" ? (
                            <ArrowUpIcon className="h-4 w-4 text-green-500 mr-1" />
                          ) : (
                            <ArrowDownIcon className="h-4 w-4 text-red-500 mr-1" />
                          )}
                          <span
                            className={`text-sm font-medium ${
                              stat.changeType === "positive"
                                ? "text-green-600"
                                : "text-red-600"
                            }`}
                          >
                            {stat.change > 0 ? "+" : ""}
                            {stat.change.toFixed(1)}%
                          </span>
                          <span className="text-sm text-gray-500 ml-1">
                            {stat.subtitle || `vs last ${period}`}
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                  <div className="bg-blue-50 p-3 rounded-lg">
                    <stat.icon className="h-6 w-6 text-blue-600" />
                  </div>
                </div>
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>

      {/* Recent Activity and Upcoming Events */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Upcoming Events */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Upcoming Events</CardTitle>
              <Button variant="outline" size="sm" asChild>
                <Link to="/events">View All</Link>
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {eventsLoading ? (
              <div className="flex justify-center py-8">
                <LoadingSpinner />
              </div>
            ) : upcomingEvents?.items && upcomingEvents.items.length > 0 ? (
              <div className="space-y-4">
                {upcomingEvents.items.map((event: Event) => (
                  <Link
                    key={event.id}
                    to={`/events/${event.id}`}
                    className="flex items-center space-x-4 p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors"
                  >
                    <div className="flex-shrink-0">
                      <div
                        className={`h-10 w-10 rounded-lg flex items-center justify-center ${
                          event.status === "active"
                            ? "bg-green-100"
                            : event.status === "published"
                            ? "bg-blue-100"
                            : "bg-gray-100"
                        }`}
                      >
                        <CalendarDaysIcon
                          className={`h-6 w-6 ${
                            event.status === "active"
                              ? "text-green-600"
                              : event.status === "published"
                              ? "text-blue-600"
                              : "text-gray-600"
                          }`}
                        />
                      </div>
                    </div>
                    <div className="flex-1 min-w-0">
                      <h4 className="text-sm font-medium text-gray-900 truncate">
                        {event.title}
                      </h4>
                      <p className="text-sm text-gray-500">
                        {event.attendees_count || 0} registered •{" "}
                        {new Date(event.start_datetime).toLocaleDateString(
                          undefined,
                          {
                            month: "short",
                            day: "numeric",
                            hour: "numeric",
                            minute: "2-digit",
                          }
                        )}
                      </p>
                    </div>
                    <div
                      className={`px-2 py-1 text-xs font-medium rounded-full ${
                        event.status === "active"
                          ? "bg-green-100 text-green-800"
                          : event.status === "published"
                          ? "bg-blue-100 text-blue-800"
                          : "bg-gray-100 text-gray-800"
                      }`}
                    >
                      {event.status}
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <div className="text-center py-8">
                <CalendarDaysIcon className="mx-auto h-12 w-12 text-gray-300" />
                <p className="mt-4 text-gray-500">No upcoming events</p>
                <Button className="mt-4" size="sm" asChild>
                  <Link to="/events/new">Create Event</Link>
                </Button>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Quick Stats */}
        <Card>
          <CardHeader>
            <CardTitle>Quick Stats</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              <div className="flex items-center justify-between py-2 border-b border-gray-100">
                <div className="flex items-center">
                  <CalendarDaysIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <span className="text-sm text-gray-600">
                    Events this {period}
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-900">
                  {stats?.events?.total ?? 0}
                </span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-gray-100">
                <div className="flex items-center">
                  <UserGroupIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <span className="text-sm text-gray-600">
                    Total registrations
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-900">
                  {stats?.attendees?.total?.toLocaleString() ?? 0}
                </span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-gray-100">
                <div className="flex items-center">
                  <QrCodeIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <span className="text-sm text-gray-600">
                    Average attendance
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-900">
                  {(stats?.engagement?.average_attendance_rate ?? 0).toFixed(1)}
                  %
                </span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-gray-100">
                <div className="flex items-center">
                  <ClockIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <span className="text-sm text-gray-600">No-shows</span>
                </div>
                <span className="text-sm font-medium text-gray-900">
                  {stats?.attendees?.no_shows ?? 0}
                </span>
              </div>
              <div className="flex items-center justify-between py-2">
                <div className="flex items-center">
                  <ChartBarIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <span className="text-sm text-gray-600">
                    Registration conversion
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-900">
                  {(
                    stats?.engagement?.registration_conversion ?? 0
                  ).toFixed(1)}
                  %
                </span>
              </div>
            </div>

            {/* Trend Chart Placeholder */}
            {stats?.trends && stats.trends.length > 0 && (
              <div className="mt-6 pt-6 border-t border-gray-100">
                <h4 className="text-sm font-medium text-gray-700 mb-4">
                  Activity Trend
                </h4>
                <div className="flex items-end justify-between h-20 space-x-1">
                  {stats.trends.slice(-7).map((trend: TrendData, index: number) => {
                    const maxValue = Math.max(
                      ...stats.trends.slice(-7).map((t: TrendData) => t.registrations || 0)
                    );
                    const height =
                      maxValue > 0
                        ? ((trend.registrations || 0) / maxValue) * 100
                        : 0;
                    return (
                      <div
                        key={index}
                        className="flex-1 bg-blue-200 rounded-t hover:bg-blue-300 transition-colors"
                        style={{ height: `${Math.max(height, 5)}%` }}
                        title={`${trend.date}: ${trend.registrations} registrations`}
                      />
                    );
                  })}
                </div>
                <div className="flex justify-between mt-2">
                  <span className="text-xs text-gray-400">
                    {stats.trends[stats.trends.length - 7]?.date
                      ? new Date(
                          stats.trends[stats.trends.length - 7].date
                        ).toLocaleDateString(undefined, {
                          month: "short",
                          day: "numeric",
                        })
                      : ""}
                  </span>
                  <span className="text-xs text-gray-400">
                    {stats.trends[stats.trends.length - 1]?.date
                      ? new Date(
                          stats.trends[stats.trends.length - 1].date
                        ).toLocaleDateString(undefined, {
                          month: "short",
                          day: "numeric",
                        })
                      : ""}
                  </span>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Dashboard;
