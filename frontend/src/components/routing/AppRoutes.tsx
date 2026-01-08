// src/components/routing/AppRoutes.tsx
import React, { Suspense, lazy } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { ProtectedRoute } from "./ProtectedRoute";
import { PublicRoute } from "./PublicRoute";
import { Layout } from "@/components/layout/Layout";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { PublicLayout } from "@/components/layout/PublicLayout";

// Lazy load pages for code splitting
const Dashboard = lazy(() => import("@/pages/dashboard/Dashboard"));
const Events = lazy(() => import("@/pages/events/Events"));
const EventDetails = lazy(() => import("@/pages/events/EventDetails"));
const CreateEvent = lazy(() => import("@/pages/events/CreateEvent"));
const EditEvent = lazy(() => import("@/pages/events/EditEvent"));
const Attendees = lazy(() => import("@/pages/attendees/Attendees"));
const AttendeeDetails = lazy(
  () => import("@/pages/attendees/AttendeeDetails")
);
const QRScanner = lazy(() => import("@/pages/scanner/QRScanner"));
const Tickets = lazy(() => import("@/pages/tickets/Tickets"));
const Reports = lazy(() => import("@/pages/reports/Reports"));
const Settings = lazy(() => import("@/pages/settings/Settings"));
const Profile = lazy(() => import("@/pages/profile/Profile"));

// Auth pages
const Login = lazy(() => import("@/pages/auth/Login"));
const Register = lazy(() => import("@/pages/auth/Register"));
const ForgotPassword = lazy(() => import("@/pages/auth/ForgotPassword"));
const ResetPassword = lazy(() => import("@/pages/auth/ResetPassword"));
const ConfirmEmail = lazy(() => import("@/pages/auth/ConfirmEmail"));

// Public pages
const PublicEventDetails = lazy(
  () => import("@/pages/public/PublicEventDetails")
);
const PublicRegistration = lazy(
  () => import("@/pages/public/PublicRegistration")
);
const NotFound = lazy(() => import("@/pages/NotFound"));

export const AppRoutes: React.FC = () => {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return <LoadingSpinner fullScreen />;
  }

  return (
    <Suspense fallback={<LoadingSpinner fullScreen />}>
      <Routes>
        {/* Public routes */}
        <Route
          path="/events/:slug"
          element={
            <PublicRoute>
              <PublicLayout>
                <PublicEventDetails />
              </PublicLayout>
            </PublicRoute>
          }
        />
        <Route
          path="/events/:slug/register"
          element={
            <PublicRoute>
              <PublicLayout>
                <PublicRegistration />
              </PublicLayout>
            </PublicRoute>
          }
        />

        {/* Auth routes */}
        <Route
          path="/auth/login"
          element={
            <PublicRoute>
              <AuthLayout>
                <Login />
              </AuthLayout>
            </PublicRoute>
          }
        />
        <Route
          path="/auth/register"
          element={
            <PublicRoute>
              <AuthLayout>
                <Register />
              </AuthLayout>
            </PublicRoute>
          }
        />
        <Route
          path="/auth/forgot-password"
          element={
            <PublicRoute>
              <AuthLayout>
                <ForgotPassword />
              </AuthLayout>
            </PublicRoute>
          }
        />
        <Route
          path="/auth/reset-password"
          element={
            <PublicRoute>
              <AuthLayout>
                <ResetPassword />
              </AuthLayout>
            </PublicRoute>
          }
        />
        <Route
          path="/auth/confirm-email"
          element={
            <PublicRoute>
              <AuthLayout>
                <ConfirmEmail />
              </AuthLayout>
            </PublicRoute>
          }
        />

        {/* Protected routes */}
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <Layout>
                <Dashboard />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events"
          element={
            <ProtectedRoute>
              <Layout>
                <Events />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events/new"
          element={
            <ProtectedRoute permissions={["events:create"]}>
              <Layout>
                <CreateEvent />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events/:id"
          element={
            <ProtectedRoute>
              <Layout>
                <EventDetails />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events/:id/edit"
          element={
            <ProtectedRoute permissions={["events:update"]}>
              <Layout>
                <EditEvent />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events/:id/attendees"
          element={
            <ProtectedRoute>
              <Layout>
                <Attendees />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events/:id/attendees/:attendeeId"
          element={
            <ProtectedRoute>
              <Layout>
                <AttendeeDetails />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/events/:id/tickets"
          element={
            <ProtectedRoute permissions={["tickets:view"]}>
              <Layout>
                <Tickets />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/scanner"
          element={
            <ProtectedRoute permissions={["tickets:scan"]}>
              <Layout>
                <QRScanner />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/reports"
          element={
            <ProtectedRoute permissions={["reports:view"]}>
              <Layout>
                <Reports />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute roles={["owner", "admin"]}>
              <Layout>
                <Settings />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/profile"
          element={
            <ProtectedRoute>
              <Layout>
                <Profile />
              </Layout>
            </ProtectedRoute>
          }
        />

        {/* Default redirects */}
        <Route
          path="/"
          element={
            isAuthenticated ? (
              <Navigate to="/dashboard" replace />
            ) : (
              <Navigate to="/auth/login" replace />
            )
          }
        />

        {/* 404 page */}
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
};
