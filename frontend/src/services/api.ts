// src/services/api.ts - HTTP Client Configuration
import axios, {
  AxiosInstance,
  AxiosRequestConfig,
  AxiosResponse,
  AxiosError,
} from "axios";
import { APIResponse, APIError } from "@/types";
import toast from "react-hot-toast";

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: process.env.REACT_APP_API_URL,
      timeout: 30000,
      headers: {
        "Content-Type": "application/json",
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors(): void {
    // Request interceptor to add auth token
    this.client.interceptors.request.use(
      (config) => {
        const token = this.getAuthToken();
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => {
        return Promise.reject(error);
      }
    );

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response: AxiosResponse) => {
        return response;
      },
      (error: AxiosError) => {
        this.handleError(error);
        return Promise.reject(error);
      }
    );
  }

  private getAuthToken(): string | null {
    // In a real app, this would come from your auth context/store
    return localStorage.getItem("auth_token");
  }

  private handleError(error: AxiosError): void {
    if (!error.response) {
      toast.error("Network error. Please check your connection.");
      return;
    }

    const { status, data } = error.response;

    switch (status) {
      case 401:
        toast.error("Session expired. Please log in again.");
        // Clear auth token - ProtectedRoute will handle redirect
        localStorage.removeItem("auth_token");
        break;
      case 403:
        toast.error(
          "Access denied. You don't have permission to perform this action."
        );
        break;
      case 404:
        toast.error("Resource not found.");
        break;
      case 422:
        // Validation errors - handle based on backend response format
        const errorData = data as any;
        if (errorData?.error?.details && Array.isArray(errorData.error.details)) {
          errorData.error.details.forEach((err: any) => {
            toast.error(err.msg || err.detail || 'Validation error');
          });
        } else if (errorData?.error?.message) {
          toast.error(errorData.error.message);
        } else if (errorData?.errors && Array.isArray(errorData.errors)) {
          // Fallback for FastAPI default validation format
          (errorData.errors as APIError[]).forEach((err: APIError) => {
            toast.error(err.detail);
          });
        } else {
          toast.error('Validation failed');
        }
        break;
      case 429:
        toast.error("Too many requests. Please slow down.");
        break;
      case 500:
        toast.error("Server error. Please try again later.");
        break;
      default:
        toast.error("An unexpected error occurred.");
    }
  }

  // Generic API methods
  async get<T>(
    url: string,
    config?: AxiosRequestConfig
  ): Promise<APIResponse<T>> {
    const response = await this.client.get(url, config);
    return response.data;
  }

  async post<T, D = unknown>(
    url: string,
    data?: D,
    config?: AxiosRequestConfig
  ): Promise<APIResponse<T>> {
    const response = await this.client.post(url, data, config);
    return response.data;
  }

  async put<T, D = unknown>(
    url: string,
    data?: D,
    config?: AxiosRequestConfig
  ): Promise<APIResponse<T>> {
    const response = await this.client.put(url, data, config);
    return response.data;
  }

  async patch<T, D = unknown>(
    url: string,
    data?: D,
    config?: AxiosRequestConfig
  ): Promise<APIResponse<T>> {
    const response = await this.client.patch(url, data, config);
    return response.data;
  }

  async delete<T>(
    url: string,
    config?: AxiosRequestConfig
  ): Promise<APIResponse<T>> {
    const response = await this.client.delete(url, config);
    return response.data;
  }

  // File upload method
  async uploadFile<T>(
    url: string,
    file: File,
    onProgress?: (progress: number) => void
  ): Promise<APIResponse<T>> {
    const formData = new FormData();
    formData.append("file", file);

    const config: AxiosRequestConfig = {
      headers: {
        "Content-Type": "multipart/form-data",
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const progress = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          onProgress(progress);
        }
      },
    };

    const response = await this.client.post(url, formData, config);
    return response.data;
  }

  // Download file method
  async downloadFile(url: string, filename?: string): Promise<void> {
    const response = await this.client.get(url, {
      responseType: "blob",
    });

    const blob = new Blob([response.data]);
    const downloadUrl = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = filename || "download";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.URL.revokeObjectURL(downloadUrl);
  }
}

export const apiClient = new ApiClient();
