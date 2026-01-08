// src/pages/events/CreateEvent.tsx
import React, { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import {
  ArrowLeftIcon,
  CalendarDaysIcon,
  MapPinIcon,
  UserGroupIcon,
  CogIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useCreateEvent } from "@/hooks/useEvents";
import { EventType } from "@/types";

interface EventFormData {
  title: string;
  description: string;
  event_type: EventType;
  start_datetime: string;
  end_datetime: string;
  timezone: string;
  location_name: string;
  location_address: string;
  location_city: string;
  is_virtual: boolean;
  virtual_url: string;
  capacity: number | "";
  registration_required: boolean;
  approval_required: boolean;
  allow_guests: boolean;
  is_public: boolean;
}

const initialFormData: EventFormData = {
  title: "",
  description: "",
  event_type: "conference",
  start_datetime: "",
  end_datetime: "",
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  location_name: "",
  location_address: "",
  location_city: "",
  is_virtual: false,
  virtual_url: "",
  capacity: "",
  registration_required: true,
  approval_required: false,
  allow_guests: true,
  is_public: true,
};

const CreateEvent: React.FC = () => {
  const navigate = useNavigate();
  const createEvent = useCreateEvent();
  const [formData, setFormData] = useState<EventFormData>(initialFormData);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [activeTab, setActiveTab] = useState<"basic" | "location" | "settings">("basic");

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>
  ) => {
    const { name, value, type } = e.target;
    const newValue =
      type === "checkbox" ? (e.target as HTMLInputElement).checked : value;
    setFormData((prev) => ({ ...prev, [name]: newValue }));
    // Clear error when field is edited
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: "" }));
    }
  };

  const validate = (): boolean => {
    const newErrors: Record<string, string> = {};

    if (!formData.title.trim()) {
      newErrors.title = "Title is required";
    }
    if (!formData.start_datetime) {
      newErrors.start_datetime = "Start date/time is required";
    }
    if (!formData.end_datetime) {
      newErrors.end_datetime = "End date/time is required";
    }
    if (
      formData.start_datetime &&
      formData.end_datetime &&
      new Date(formData.start_datetime) >= new Date(formData.end_datetime)
    ) {
      newErrors.end_datetime = "End time must be after start time";
    }
    if (formData.is_virtual && !formData.virtual_url.trim()) {
      newErrors.virtual_url = "Virtual event URL is required";
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    try {
      const eventData = {
        title: formData.title,
        description: formData.description || undefined,
        event_type: formData.event_type,
        start_datetime: new Date(formData.start_datetime).toISOString(),
        end_datetime: new Date(formData.end_datetime).toISOString(),
        timezone: formData.timezone,
        location: {
          name: formData.location_name || undefined,
          address_line1: formData.location_address || undefined,
          city: formData.location_city || undefined,
          is_virtual: formData.is_virtual,
          virtual_url: formData.is_virtual ? formData.virtual_url : undefined,
        },
        capacity: formData.capacity ? Number(formData.capacity) : undefined,
        registration_required: formData.registration_required,
        approval_required: formData.approval_required,
        allow_guests: formData.allow_guests,
        is_public: formData.is_public,
        settings: {
          check_in_enabled: true,
          check_out_enabled: false,
          qr_code_required: true,
          reminder_emails: true,
          confirmation_email: true,
          custom_fields: [],
        },
      };

      const newEvent = await createEvent.mutateAsync(eventData);
      navigate(`/events/${newEvent.id}`);
    } catch (error) {
      // Error handled by mutation
    }
  };

  const tabs = [
    { key: "basic", label: "Basic Info", icon: CalendarDaysIcon },
    { key: "location", label: "Location", icon: MapPinIcon },
    { key: "settings", label: "Settings", icon: CogIcon },
  ];

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center space-x-4">
        <Button variant="outline" size="sm" asChild>
          <Link to="/events">
            <ArrowLeftIcon className="h-4 w-4" />
          </Link>
        </Button>
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Create Event</h1>
          <p className="text-gray-600 mt-1">
            Create a new event for your organization
          </p>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="flex space-x-8">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`flex items-center py-4 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.key
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300"
              }`}
            >
              <tab.icon className="h-5 w-5 mr-2" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      <form onSubmit={handleSubmit}>
        {/* Basic Info Tab */}
        {activeTab === "basic" && (
          <Card>
            <CardHeader>
              <CardTitle>Event Information</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Event Title *
                </label>
                <input
                  type="text"
                  name="title"
                  value={formData.title}
                  onChange={handleChange}
                  placeholder="Enter event title"
                  className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 ${
                    errors.title ? "border-red-500" : "border-gray-300"
                  }`}
                />
                {errors.title && (
                  <p className="text-red-500 text-sm mt-1">{errors.title}</p>
                )}
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Description
                </label>
                <textarea
                  name="description"
                  value={formData.description}
                  onChange={handleChange}
                  rows={4}
                  placeholder="Describe your event..."
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Event Type
                </label>
                <select
                  name="event_type"
                  value={formData.event_type}
                  onChange={handleChange}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value="conference">Conference</option>
                  <option value="workshop">Workshop</option>
                  <option value="meetup">Meetup</option>
                  <option value="webinar">Webinar</option>
                  <option value="training">Training</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Start Date & Time *
                  </label>
                  <input
                    type="datetime-local"
                    name="start_datetime"
                    value={formData.start_datetime}
                    onChange={handleChange}
                    className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 ${
                      errors.start_datetime ? "border-red-500" : "border-gray-300"
                    }`}
                  />
                  {errors.start_datetime && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.start_datetime}
                    </p>
                  )}
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    End Date & Time *
                  </label>
                  <input
                    type="datetime-local"
                    name="end_datetime"
                    value={formData.end_datetime}
                    onChange={handleChange}
                    className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 ${
                      errors.end_datetime ? "border-red-500" : "border-gray-300"
                    }`}
                  />
                  {errors.end_datetime && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.end_datetime}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Capacity
                </label>
                <input
                  type="number"
                  name="capacity"
                  value={formData.capacity}
                  onChange={handleChange}
                  min="1"
                  placeholder="Unlimited"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
                <p className="text-sm text-gray-500 mt-1">
                  Leave empty for unlimited capacity
                </p>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Location Tab */}
        {activeTab === "location" && (
          <Card>
            <CardHeader>
              <CardTitle>Event Location</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="flex items-center space-x-4">
                <label className="flex items-center">
                  <input
                    type="radio"
                    name="is_virtual"
                    checked={!formData.is_virtual}
                    onChange={() =>
                      setFormData((prev) => ({ ...prev, is_virtual: false }))
                    }
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500"
                  />
                  <span className="ml-2 text-sm text-gray-700">In-Person</span>
                </label>
                <label className="flex items-center">
                  <input
                    type="radio"
                    name="is_virtual"
                    checked={formData.is_virtual}
                    onChange={() =>
                      setFormData((prev) => ({ ...prev, is_virtual: true }))
                    }
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500"
                  />
                  <span className="ml-2 text-sm text-gray-700">Virtual</span>
                </label>
              </div>

              {formData.is_virtual ? (
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Virtual Event URL *
                  </label>
                  <input
                    type="url"
                    name="virtual_url"
                    value={formData.virtual_url}
                    onChange={handleChange}
                    placeholder="https://zoom.us/j/..."
                    className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 ${
                      errors.virtual_url ? "border-red-500" : "border-gray-300"
                    }`}
                  />
                  {errors.virtual_url && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.virtual_url}
                    </p>
                  )}
                </div>
              ) : (
                <>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Venue Name
                    </label>
                    <input
                      type="text"
                      name="location_name"
                      value={formData.location_name}
                      onChange={handleChange}
                      placeholder="e.g., Convention Center"
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Address
                    </label>
                    <input
                      type="text"
                      name="location_address"
                      value={formData.location_address}
                      onChange={handleChange}
                      placeholder="Street address"
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      City
                    </label>
                    <input
                      type="text"
                      name="location_city"
                      value={formData.location_city}
                      onChange={handleChange}
                      placeholder="City"
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    />
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        )}

        {/* Settings Tab */}
        {activeTab === "settings" && (
          <Card>
            <CardHeader>
              <CardTitle>Event Settings</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="space-y-4">
                <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                  <div>
                    <span className="font-medium text-gray-900">
                      Registration Required
                    </span>
                    <p className="text-sm text-gray-500">
                      Attendees must register before the event
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    name="registration_required"
                    checked={formData.registration_required}
                    onChange={handleChange}
                    className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
                  />
                </label>

                <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                  <div>
                    <span className="font-medium text-gray-900">
                      Approval Required
                    </span>
                    <p className="text-sm text-gray-500">
                      Registrations require manual approval
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    name="approval_required"
                    checked={formData.approval_required}
                    onChange={handleChange}
                    className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
                  />
                </label>

                <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                  <div>
                    <span className="font-medium text-gray-900">
                      Allow Guests
                    </span>
                    <p className="text-sm text-gray-500">
                      Attendees can bring additional guests
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    name="allow_guests"
                    checked={formData.allow_guests}
                    onChange={handleChange}
                    className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
                  />
                </label>

                <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                  <div>
                    <span className="font-medium text-gray-900">
                      Public Event
                    </span>
                    <p className="text-sm text-gray-500">
                      Event is visible to anyone with the link
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    name="is_public"
                    checked={formData.is_public}
                    onChange={handleChange}
                    className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
                  />
                </label>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Form Actions */}
        <div className="flex items-center justify-between pt-6 border-t border-gray-200 mt-6">
          <Button variant="outline" type="button" asChild>
            <Link to="/events">Cancel</Link>
          </Button>
          <div className="flex space-x-3">
            {activeTab !== "basic" && (
              <Button
                variant="outline"
                type="button"
                onClick={() =>
                  setActiveTab(
                    activeTab === "settings" ? "location" : "basic"
                  )
                }
              >
                Previous
              </Button>
            )}
            {activeTab !== "settings" ? (
              <Button
                type="button"
                onClick={() =>
                  setActiveTab(activeTab === "basic" ? "location" : "settings")
                }
              >
                Next
              </Button>
            ) : (
              <Button type="submit" disabled={createEvent.isPending}>
                {createEvent.isPending ? (
                  <>
                    <LoadingSpinner size="sm" className="mr-2" />
                    Creating...
                  </>
                ) : (
                  "Create Event"
                )}
              </Button>
            )}
          </div>
        </div>
      </form>
    </div>
  );
};

export default CreateEvent;
