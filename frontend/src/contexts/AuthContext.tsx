// src/contexts/AuthContext.tsx
import React, {
  createContext,
  useContext,
  useEffect,
  useState,
  ReactNode,
} from "react";
import {
  CognitoUser,
  CognitoUserPool,
  CognitoUserSession,
  AuthenticationDetails,
  CognitoUserAttribute,
} from "amazon-cognito-identity-js";
import { v4 as uuidv4 } from "uuid";
// User and Organization are used in AuthState type definition
// eslint-disable-next-line @typescript-eslint/no-unused-vars
import type { User, Organization } from "@/types";
import { AuthState } from "@/types";
import { userService } from "@/services/userService";
import { showToast } from "@/components/ui/Toast";

// AWS Cognito Configuration
const poolData = {
  UserPoolId: process.env.REACT_APP_COGNITO_USER_POOL_ID!,
  ClientId: process.env.REACT_APP_COGNITO_USER_POOL_CLIENT_ID!,
};

const userPool = new CognitoUserPool(poolData);

interface AuthContextValue extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  register: (
    email: string,
    password: string,
    firstName: string,
    lastName: string
  ) => Promise<void>;
  confirmEmail: (email: string, code: string) => Promise<void>;
  forgotPassword: (email: string) => Promise<void>;
  resetPassword: (
    email: string,
    code: string,
    newPassword: string
  ) => Promise<void>;
  refreshToken: () => Promise<void>;
  switchOrganization: (organizationId: string) => Promise<void>;
  checkAuth: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [state, setState] = useState<AuthState>({
    user: null,
    currentOrganization: null,
    token: null,
    isAuthenticated: false,
    isLoading: true,
    permissions: [],
  });

  // Check authentication status on mount
  useEffect(() => {
    checkAuth();
  }, []);

  const checkAuth = async (): Promise<void> => {
    try {
      setState((prev) => ({ ...prev, isLoading: true }));

      const currentUser = userPool.getCurrentUser();
      if (!currentUser) {
        setState((prev) => ({ ...prev, isLoading: false }));
        return;
      }

      return new Promise((resolve) => {
        currentUser.getSession(
          (err: Error | null, session: CognitoUserSession | null) => {
            if (err || !session?.isValid()) {
              setState((prev) => ({ ...prev, isLoading: false }));
              resolve();
              return;
            }

            const token = session.getIdToken().getJwtToken();

            // Sync token to localStorage for API client interceptor
            localStorage.setItem("auth_token", token);

            // Fetch user data from our API
            userService
              .getCurrentUser()
              .then((userData) => {
                setState((prev) => ({
                  ...prev,
                  user: userData.user,
                  currentOrganization: userData.current_organization,
                  token,
                  isAuthenticated: true,
                  permissions: userData.permissions || [],
                  isLoading: false,
                }));
              })
              .catch((error) => {
                console.error("Failed to fetch user data:", error);
                setState((prev) => ({ ...prev, isLoading: false }));
              });

            resolve();
          }
        );
      });
    } catch (error) {
      console.error("Auth check failed:", error);
      setState((prev) => ({ ...prev, isLoading: false }));
    }
  };

  const login = async (email: string, password: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      setState((prev) => ({ ...prev, isLoading: true }));

      const authenticationDetails = new AuthenticationDetails({
        Username: email,
        Password: password,
      });

      const cognitoUser = new CognitoUser({
        Username: email,
        Pool: userPool,
      });

      cognitoUser.authenticateUser(authenticationDetails, {
        onSuccess: async (session: CognitoUserSession) => {
          const token = session.getIdToken().getJwtToken();

          // Sync token to localStorage for API client interceptor
          localStorage.setItem("auth_token", token);

          try {
            // Fetch user data from our API
            const userData = await userService.getCurrentUser();

            setState((prev) => ({
              ...prev,
              user: userData.user,
              currentOrganization: userData.current_organization,
              token,
              isAuthenticated: true,
              permissions: userData.permissions || [],
              isLoading: false,
            }));

            showToast.success("Login successful!");
            resolve();
          } catch (error) {
            console.error("Failed to fetch user data after login:", error);
            showToast.error("Failed to fetch user data");
            setState((prev) => ({ ...prev, isLoading: false }));
            reject(error);
          }
        },
        onFailure: (err: Error) => {
          console.error("Login failed:", err);
          setState((prev) => ({ ...prev, isLoading: false }));

          let errorMessage = "Login failed";
          if (err.message.includes("NotAuthorizedException")) {
            errorMessage = "Invalid email or password";
          } else if (err.message.includes("UserNotConfirmedException")) {
            errorMessage = "Please confirm your email address";
          } else if (err.message.includes("UserNotFoundException")) {
            errorMessage = "User not found";
          }

          showToast.error(errorMessage);
          reject(err);
        },
        newPasswordRequired: (userAttributes: any) => {
          // Handle new password required (first login)
          showToast.error("New password required. Please contact support.");
          setState((prev) => ({ ...prev, isLoading: false }));
          reject(new Error("New password required"));
        },
      });
    });
  };

  const register = async (
    email: string,
    password: string,
    firstName: string,
    lastName: string
  ): Promise<void> => {
    return new Promise((resolve, reject) => {
      setState((prev) => ({ ...prev, isLoading: true }));

      const attributeList = [
        new CognitoUserAttribute({
          Name: "email",
          Value: email,
        }),
        new CognitoUserAttribute({
          Name: "given_name",
          Value: firstName,
        }),
        new CognitoUserAttribute({
          Name: "family_name",
          Value: lastName,
        }),
      ];

      // Generate a unique UUID for the username since Cognito is configured
      // to not allow email addresses as usernames (but allows email alias)
      const username = uuidv4();

      userPool.signUp(username, password, attributeList, [], (err, result) => {
        setState((prev) => ({ ...prev, isLoading: false }));

        if (err) {
          console.error("Registration failed:", err);

          let errorMessage = "Registration failed";
          if (err.message.includes("UsernameExistsException")) {
            errorMessage = "An account with this email already exists";
          } else if (err.message.includes("InvalidPasswordException")) {
            errorMessage = "Password does not meet requirements";
          }

          showToast.error(errorMessage);
          reject(err);
          return;
        }

        // Store the username (UUID) for verification step
        localStorage.setItem("pendingUsername", username);

        showToast.success(
          "Registration successful! Please check your email for verification code."
        );
        resolve();
      });
    });
  };

  const confirmEmail = async (email: string, code: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      // Use the stored UUID username if available, otherwise fall back to email
      // (though verify usually requires the actual username)
      const storedUsername = localStorage.getItem("pendingUsername");
      const usernameToUse = storedUsername || email;

      const cognitoUser = new CognitoUser({
        Username: usernameToUse,
        Pool: userPool,
      });

      cognitoUser.confirmRegistration(code, true, (err) => {
        if (err) {
          console.error("Email confirmation failed:", err);

          let errorMessage = "Email confirmation failed";
          if (err.message.includes("CodeMismatchException")) {
            errorMessage = "Invalid verification code";
          } else if (err.message.includes("ExpiredCodeException")) {
            errorMessage = "Verification code has expired";
          }

          showToast.error(errorMessage);
          reject(err);
          return;
        }

        // Cleanup
        localStorage.removeItem("pendingUsername");

        showToast.success("Email confirmed successfully! You can now log in.");
        resolve();
      });
    });
  };

  const forgotPassword = async (email: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      const cognitoUser = new CognitoUser({
        Username: email,
        Pool: userPool,
      });

      cognitoUser.forgotPassword({
        onSuccess: () => {
          showToast.success("Password reset code sent to your email");
          resolve();
        },
        onFailure: (err: Error) => {
          console.error("Forgot password failed:", err);
          showToast.error("Failed to send password reset code");
          reject(err);
        },
      });
    });
  };

  const resetPassword = async (
    email: string,
    code: string,
    newPassword: string
  ): Promise<void> => {
    return new Promise((resolve, reject) => {
      const cognitoUser = new CognitoUser({
        Username: email,
        Pool: userPool,
      });

      cognitoUser.confirmPassword(code, newPassword, {
        onSuccess: () => {
          showToast.success("Password reset successful! You can now log in.");
          resolve();
        },
        onFailure: (err: Error) => {
          console.error("Password reset failed:", err);

          let errorMessage = "Password reset failed";
          if (err.message.includes("CodeMismatchException")) {
            errorMessage = "Invalid reset code";
          } else if (err.message.includes("ExpiredCodeException")) {
            errorMessage = "Reset code has expired";
          }

          showToast.error(errorMessage);
          reject(err);
        },
      });
    });
  };

  const refreshToken = async (): Promise<void> => {
    return new Promise((resolve, reject) => {
      const currentUser = userPool.getCurrentUser();
      if (!currentUser) {
        reject(new Error("No current user"));
        return;
      }

      currentUser.getSession(
        (err: Error | null, session: CognitoUserSession | null) => {
          if (err || !session) {
            reject(err || new Error("No session"));
            return;
          }

          const refreshToken = session.getRefreshToken();
          currentUser.refreshSession(refreshToken, (refreshErr, newSession) => {
            if (refreshErr) {
              reject(refreshErr);
              return;
            }

            const token = newSession.getIdToken().getJwtToken();
            setState((prev) => ({ ...prev, token }));
            resolve();
          });
        }
      );
    });
  };

  const switchOrganization = async (organizationId: string): Promise<void> => {
    try {
      setState((prev) => ({ ...prev, isLoading: true }));

      const userData = await userService.switchOrganization(organizationId);

      setState((prev) => ({
        ...prev,
        currentOrganization: userData.current_organization,
        permissions: userData.permissions || [],
        isLoading: false,
      }));

      showToast.success(`Switched to ${userData.current_organization?.name}`);
    } catch (error) {
      console.error("Failed to switch organization:", error);
      showToast.error("Failed to switch organization");
      setState((prev) => ({ ...prev, isLoading: false }));
      throw error;
    }
  };

  const logout = async (): Promise<void> => {
    return new Promise((resolve) => {
      const currentUser = userPool.getCurrentUser();
      if (currentUser) {
        currentUser.signOut();
      }

      // Clear token from localStorage
      localStorage.removeItem("auth_token");

      setState({
        user: null,
        currentOrganization: null,
        token: null,
        isAuthenticated: false,
        isLoading: false,
        permissions: [],
      });

      showToast.success("Logged out successfully");
      resolve();
    });
  };

  const value: AuthContextValue = {
    ...state,
    login,
    logout,
    register,
    confirmEmail,
    forgotPassword,
    resetPassword,
    refreshToken,
    switchOrganization,
    checkAuth,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextValue => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};

// Hook for checking permissions
export const usePermissions = () => {
  const { permissions, currentOrganization } = useAuth();

  const hasPermission = (resource: string, action: string): boolean => {
    return permissions.some(
      (permission) =>
        permission.resource === resource && permission.actions.includes(action)
    );
  };

  const hasRole = (role: string): boolean => {
    // Implementation depends on how roles are stored
    // This is a simplified version
    return (
      currentOrganization?.users?.some((orgUser) => orgUser.role === role) ||
      false
    );
  };

  const isOwner = (): boolean => hasRole("owner");
  const isAdmin = (): boolean => hasRole("admin") || isOwner();
  const isManager = (): boolean => hasRole("manager") || isAdmin();
  const isStaff = (): boolean => hasRole("staff") || isManager();

  return {
    hasPermission,
    hasRole,
    isOwner,
    isAdmin,
    isManager,
    isStaff,
    permissions,
  };
};
