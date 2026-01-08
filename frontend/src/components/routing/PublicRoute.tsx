// src/components/routing/PublicRoute.tsx
import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";

interface PublicRouteProps {
  children: React.ReactNode;
  redirectTo?: string;
}

export const PublicRoute: React.FC<PublicRouteProps> = ({
  children,
  redirectTo = "/dashboard",
}) => {
  const { isAuthenticated } = useAuth();

  // For auth pages, redirect authenticated users
  if (isAuthenticated && window.location.pathname.startsWith("/auth")) {
    return <Navigate to={redirectTo} replace />;
  }

  return <>{children}</>;
};
