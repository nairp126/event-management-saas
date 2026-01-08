// src/pages/public/PublicEventDetails.tsx
import React from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import {
  CalendarDaysIcon,
  MapPinIcon,
  ClockIcon,
  UserGroupIcon,
  TicketIcon,
  ShareIcon,
  ExclamationCircleIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useQuery } from "@tanstack/react-query";
import { eventService } from "@/services/eventService";
import { showToast } from "@/components/ui/Toast";

const PublicEventDetails: React.FC = () => {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();

  const { data: event, isLoading, error } = useQuery({
    queryKey: ["public-event", slug],
    queryFn: () => eventService.getPublicEvent(slug!),
    enabled: !!slug,
  });

  const handleShare = () => {
    const url = window.location.href;
    if (navigator.share) {
      navigator.share({
        title: event?.title,
        text: event?.description,
        url,
      });
    } else {
      navigator.clipboard.writeText(url);
      showToast.success("Link copied to clipboard!");
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString(undefined, {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  };

  const formatTime = (dateString: string) => {
    return new Date(dateString).toLocaleTimeString(undefined, {
      hour: "numeric",
      minute: "2-digit",
    });
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (error || !event) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <ExclamationCircleIcon className="h-16 w-16 text-gray-400 mx-auto mb-4" />
          <h2 className="text-2xl font-bold text-gray-900 mb-2">Event Not Found</h2>
          <p className="text-gray-600 mb-6">
            This event may not exist or is no longer available.
          </p>
          <Button variant="outline" onClick={() => window.history.back()}>
            Go Back
          </Button>
        </div>
      </div>
    );
  }

  const isRegistrationOpen = event.status === "published" || event.status === "active";
  const isFull = event.capacity && (event.attendees_count ?? 0) >= event.capacity;

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Hero Section */}
      <div className="bg-gradient-to-br from-blue-600 to-blue-800 text-white">
        <div className="max-w-4xl mx-auto px-4 py-16 sm:py-24">
          <div className="flex items-center justify-between mb-6">
            <span className="px-3 py-1 bg-white bg-opacity-20 rounded-full text-sm font-medium capitalize">
              {event.event_type}
            </span>
            <button
              onClick={handleShare}
              className="p-2 bg-white bg-opacity-20 rounded-full hover:bg-opacity-30 transition"
            >
              <ShareIcon className="h-5 w-5" />
            </button>
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold mb-4">{event.title}</h1>
          <div className="flex flex-wrap items-center gap-4 text-blue-100">
            <div className="flex items-center">
              <CalendarDaysIcon className="h-5 w-5 mr-2" />
              {formatDate(event.start_datetime)}
            </div>
            <div className="flex items-center">
              <ClockIcon className="h-5 w-5 mr-2" />
              {formatTime(event.start_datetime)} -{" "}
              {formatTime(event.end_datetime)}
            </div>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-4xl mx-auto px-4 py-12">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Main Content */}
          <div className="lg:col-span-2 space-y-8">
            {/* Description */}
            <Card>
              <CardContent className="p-6">
                <h2 className="text-xl font-bold text-gray-900 mb-4">
                  About This Event
                </h2>
                <div className="prose prose-gray max-w-none">
                  {event.description ? (
                    <p className="whitespace-pre-wrap">{event.description}</p>
                  ) : (
                    <p className="text-gray-500 italic">
                      No description provided for this event.
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>

            {/* Location */}
            <Card>
              <CardContent className="p-6">
                <h2 className="text-xl font-bold text-gray-900 mb-4">Location</h2>
                <div className="flex items-start">
                  <MapPinIcon className="h-6 w-6 text-gray-400 mr-3 flex-shrink-0" />
                  {event.location?.is_virtual ? (
                    <div>
                      <p className="font-medium text-gray-900">Virtual Event</p>
                      <p className="text-gray-600 mt-1">
                        Join link will be provided after registration
                      </p>
                    </div>
                  ) : (
                    <div>
                      {event.location?.name && (
                        <p className="font-medium text-gray-900">
                          {event.location.name}
                        </p>
                      )}
                      {event.location?.address_line1 && (
                        <p className="text-gray-600">{event.location.address_line1}</p>
                      )}
                      {(event.location?.city || event.location?.country) && (
                        <p className="text-gray-600">
                          {[event.location.city, event.location.country]
                            .filter(Boolean)
                            .join(", ")}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {/* Registration Card */}
            <Card className="sticky top-6">
              <CardContent className="p-6">
                <div className="text-center mb-6">
                  <div className="flex items-center justify-center text-gray-600 mb-2">
                    <UserGroupIcon className="h-5 w-5 mr-2" />
                    <span>
                      {event.attendees_count || 0}
                      {event.capacity ? ` / ${event.capacity}` : ""} registered
                    </span>
                  </div>
                  {event.capacity && (
                    <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
                      <div
                        className="bg-blue-600 h-2 rounded-full"
                        style={{
                          width: `${Math.min(
                            ((event.attendees_count ?? 0) / event.capacity) * 100,
                            100
                          )}%`,
                        }}
                      />
                    </div>
                  )}
                </div>

                {isRegistrationOpen ? (
                  isFull ? (
                    <div className="text-center">
                      <p className="text-red-600 font-medium mb-4">
                        This event is fully booked
                      </p>
                      <Button variant="outline" className="w-full" disabled>
                        Registration Closed
                      </Button>
                    </div>
                  ) : (
                    <>
                      <Button
                        className="w-full mb-4"
                        size="lg"
                        onClick={() => navigate(`/events/${slug}/register`)}
                      >
                        <TicketIcon className="h-5 w-5 mr-2" />
                        Register Now
                      </Button>
                      <p className="text-center text-sm text-gray-500">
                        {event.registration_required
                          ? "Registration is required"
                          : "Free registration"}
                      </p>
                    </>
                  )
                ) : (
                  <div className="text-center">
                    <p className="text-gray-600 font-medium mb-4">
                      {event.status === "completed"
                        ? "This event has ended"
                        : "Registration is not open yet"}
                    </p>
                    <Button variant="outline" className="w-full" disabled>
                      Not Available
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Event Info */}
            <Card>
              <CardContent className="p-6 space-y-4">
                <div className="flex items-center">
                  <CalendarDaysIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <div>
                    <p className="text-sm text-gray-500">Date</p>
                    <p className="font-medium text-gray-900">
                      {formatDate(event.start_datetime)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center">
                  <ClockIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <div>
                    <p className="text-sm text-gray-500">Time</p>
                    <p className="font-medium text-gray-900">
                      {formatTime(event.start_datetime)} -{" "}
                      {formatTime(event.end_datetime)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center">
                  <MapPinIcon className="h-5 w-5 text-gray-400 mr-3" />
                  <div>
                    <p className="text-sm text-gray-500">Location</p>
                    <p className="font-medium text-gray-900">
                      {event.location?.is_virtual
                        ? "Virtual Event"
                        : event.location?.city || "In Person"}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PublicEventDetails;
