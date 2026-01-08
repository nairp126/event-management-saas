// src/pages/scanner/QRScanner.tsx
import React, { useState, useEffect, useRef, useCallback } from "react";
import { Link } from "react-router-dom";
import {
  QrCodeIcon,
  CameraIcon,
  CheckCircleIcon,
  XCircleIcon,
  ExclamationTriangleIcon,
  ClockIcon,
  UserIcon,
  ArrowPathIcon,
  CalendarDaysIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useQRScanner } from "@/hooks/useQRScanner";
import { useEvents } from "@/hooks/useEvents";
import type { Event, Attendee, EventFilters } from "@/types";

interface ScanHistoryItem {
  id: string;
  attendeeName: string;
  eventTitle: string;
  timestamp: Date;
  success: boolean;
  message: string;
}

const QRScanner: React.FC = () => {
  const { handleScan, isValidating, isProcessingScan } = useQRScanner();
  const [selectedEventId, setSelectedEventId] = useState<string>("");
  const [manualCode, setManualCode] = useState("");
  const [scanHistory, setScanHistory] = useState<ScanHistoryItem[]>([]);
  const [lastResult, setLastResult] = useState<{
    success: boolean;
    message: string;
    attendee?: Attendee;
  } | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const scanningRef = useRef(false);

  // Fetch active events for selection
  const { data: eventsData } = useEvents({ status: ["active", "published"] } as EventFilters);

  // Start camera
  const startCamera = async () => {
    try {
      setCameraError(null);
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        streamRef.current = stream;
        setCameraActive(true);
        scanningRef.current = true;
        requestAnimationFrame(scanFrame);
      }
    } catch (err: unknown) {
      const error = err as Error & { name: string };
      console.error("Camera error:", err);
      setCameraError(
        error.name === "NotAllowedError"
          ? "Camera access denied. Please allow camera permissions."
          : "Failed to access camera. Please use manual entry."
      );
    }
  };

  // Stop camera
  const stopCamera = () => {
    scanningRef.current = false;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopCamera();
    };
  }, []);

  // Scan frame for QR code (placeholder - would need a QR library like jsQR)
  const scanFrame = useCallback(() => {
    if (!scanningRef.current || !videoRef.current || !canvasRef.current) return;

    const video = videoRef.current;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");

    if (video.readyState === video.HAVE_ENOUGH_DATA && ctx) {
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

      // Note: In a real implementation, you would use a library like jsQR here
      // const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
      // const code = jsQR(imageData.data, imageData.width, imageData.height);
      // if (code) { handleQRDetected(code.data); }
    }

    if (scanningRef.current) {
      requestAnimationFrame(scanFrame);
    }
  }, []);

  // Handle scan (either from camera or manual entry)
  const processScan = async (qrData: string) => {
    if (isValidating || isProcessingScan) return;

    const result = await handleScan(qrData, "Scanner");

    setLastResult({
      success: result.success,
      message: result.message,
      attendee: result.attendee,
    });

    // Add to history
    const historyItem: ScanHistoryItem = {
      id: Date.now().toString(),
      attendeeName: result.attendee
        ? `${result.attendee.first_name} ${result.attendee.last_name}`
        : "Unknown",
      eventTitle: result.attendee?.event_title || "Unknown Event",
      timestamp: new Date(),
      success: result.success,
      message: result.message,
    };
    setScanHistory((prev) => [historyItem, ...prev.slice(0, 19)]);

    // Clear result after 5 seconds
    setTimeout(() => {
      setLastResult(null);
    }, 5000);
  };

  const handleManualSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (manualCode.trim()) {
      processScan(manualCode.trim());
      setManualCode("");
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-gray-900">QR Scanner</h1>
        <p className="text-gray-600 mt-1">
          Scan attendee QR codes for check-in
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Scanner Section */}
        <div className="lg:col-span-2 space-y-6">
          {/* Event Selection */}
          <Card>
            <CardContent className="p-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Select Event (Optional)
              </label>
              <select
                value={selectedEventId}
                onChange={(e) => setSelectedEventId(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="">All Events</option>
                {eventsData?.items?.map((event: Event) => (
                  <option key={event.id} value={event.id}>
                    {event.title}
                  </option>
                ))}
              </select>
            </CardContent>
          </Card>

          {/* Camera View */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Camera Scanner</CardTitle>
                <Button
                  variant={cameraActive ? "outline" : "default"}
                  onClick={cameraActive ? stopCamera : startCamera}
                >
                  {cameraActive ? (
                    <>
                      <XCircleIcon className="h-4 w-4 mr-2" />
                      Stop Camera
                    </>
                  ) : (
                    <>
                      <CameraIcon className="h-4 w-4 mr-2" />
                      Start Camera
                    </>
                  )}
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <div className="relative aspect-video bg-gray-900 rounded-lg overflow-hidden">
                {cameraActive ? (
                  <>
                    <video
                      ref={videoRef}
                      autoPlay
                      playsInline
                      muted
                      className="w-full h-full object-cover"
                    />
                    <canvas ref={canvasRef} className="hidden" />
                    {/* Scanning overlay */}
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="w-64 h-64 border-2 border-white rounded-lg relative">
                        <div className="absolute top-0 left-0 w-8 h-8 border-t-4 border-l-4 border-blue-500 rounded-tl-lg" />
                        <div className="absolute top-0 right-0 w-8 h-8 border-t-4 border-r-4 border-blue-500 rounded-tr-lg" />
                        <div className="absolute bottom-0 left-0 w-8 h-8 border-b-4 border-l-4 border-blue-500 rounded-bl-lg" />
                        <div className="absolute bottom-0 right-0 w-8 h-8 border-b-4 border-r-4 border-blue-500 rounded-br-lg" />
                        {/* Scanning line animation */}
                        <div className="absolute left-0 right-0 h-0.5 bg-blue-500 animate-pulse" style={{ top: "50%" }} />
                      </div>
                    </div>
                    {(isValidating || isProcessingScan) && (
                      <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
                        <LoadingSpinner size="lg" />
                      </div>
                    )}
                  </>
                ) : (
                  <div className="w-full h-full flex flex-col items-center justify-center text-gray-400">
                    <QrCodeIcon className="h-16 w-16 mb-4" />
                    <p>Camera is off</p>
                    <p className="text-sm mt-2">
                      Click "Start Camera" to begin scanning
                    </p>
                  </div>
                )}
              </div>
              {cameraError && (
                <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg">
                  <div className="flex items-center">
                    <ExclamationTriangleIcon className="h-5 w-5 text-red-500 mr-2" />
                    <p className="text-red-700">{cameraError}</p>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Manual Entry */}
          <Card>
            <CardHeader>
              <CardTitle>Manual Entry</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleManualSubmit} className="flex gap-4">
                <input
                  type="text"
                  value={manualCode}
                  onChange={(e) => setManualCode(e.target.value)}
                  placeholder="Enter ticket ID or QR code data..."
                  className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
                <Button
                  type="submit"
                  disabled={!manualCode.trim() || isValidating || isProcessingScan}
                >
                  {isValidating || isProcessingScan ? (
                    <LoadingSpinner size="sm" />
                  ) : (
                    "Check In"
                  )}
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Last Result */}
          {lastResult && (
            <Card
              className={`border-2 ${
                lastResult.success
                  ? "border-green-500 bg-green-50"
                  : "border-red-500 bg-red-50"
              }`}
            >
              <CardContent className="p-6">
                <div className="flex items-center">
                  {lastResult.success ? (
                    <CheckCircleIcon className="h-12 w-12 text-green-500 mr-4" />
                  ) : (
                    <XCircleIcon className="h-12 w-12 text-red-500 mr-4" />
                  )}
                  <div>
                    <h3
                      className={`text-xl font-bold ${
                        lastResult.success ? "text-green-800" : "text-red-800"
                      }`}
                    >
                      {lastResult.success ? "Check-in Successful!" : "Check-in Failed"}
                    </h3>
                    <p
                      className={`${
                        lastResult.success ? "text-green-700" : "text-red-700"
                      }`}
                    >
                      {lastResult.message}
                    </p>
                    {lastResult.attendee && (
                      <div className="mt-2 text-green-700">
                        <p className="font-medium">
                          {lastResult.attendee.first_name} {lastResult.attendee.last_name}
                        </p>
                        <p className="text-sm">{lastResult.attendee.email}</p>
                      </div>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          {/* Quick Stats */}
          <Card>
            <CardHeader>
              <CardTitle>Scan Statistics</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center">
                    <CheckCircleIcon className="h-5 w-5 text-green-500 mr-2" />
                    <span className="text-gray-600">Successful</span>
                  </div>
                  <span className="text-xl font-bold text-gray-900">
                    {scanHistory.filter((h) => h.success).length}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center">
                    <XCircleIcon className="h-5 w-5 text-red-500 mr-2" />
                    <span className="text-gray-600">Failed</span>
                  </div>
                  <span className="text-xl font-bold text-gray-900">
                    {scanHistory.filter((h) => !h.success).length}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center">
                    <ArrowPathIcon className="h-5 w-5 text-blue-500 mr-2" />
                    <span className="text-gray-600">Total Scans</span>
                  </div>
                  <span className="text-xl font-bold text-gray-900">
                    {scanHistory.length}
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Recent Scans */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Recent Scans</CardTitle>
                {scanHistory.length > 0 && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setScanHistory([])}
                  >
                    Clear
                  </Button>
                )}
              </div>
            </CardHeader>
            <CardContent>
              {scanHistory.length > 0 ? (
                <div className="space-y-3 max-h-96 overflow-y-auto">
                  {scanHistory.map((item) => (
                    <div
                      key={item.id}
                      className={`p-3 rounded-lg border ${
                        item.success
                          ? "border-green-200 bg-green-50"
                          : "border-red-200 bg-red-50"
                      }`}
                    >
                      <div className="flex items-start">
                        {item.success ? (
                          <CheckCircleIcon className="h-5 w-5 text-green-500 mr-2 flex-shrink-0" />
                        ) : (
                          <XCircleIcon className="h-5 w-5 text-red-500 mr-2 flex-shrink-0" />
                        )}
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-gray-900 truncate">
                            {item.attendeeName}
                          </p>
                          <p className="text-sm text-gray-500 truncate">
                            {item.eventTitle}
                          </p>
                          <p className="text-xs text-gray-400 mt-1">
                            {item.timestamp.toLocaleTimeString()}
                          </p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  <ClockIcon className="h-8 w-8 mx-auto mb-2 text-gray-300" />
                  <p>No scans yet</p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Quick Links */}
          <Card>
            <CardHeader>
              <CardTitle>Quick Links</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Button variant="outline" className="w-full justify-start" asChild>
                <Link to="/events">
                  <CalendarDaysIcon className="h-4 w-4 mr-2" />
                  View Events
                </Link>
              </Button>
              <Button variant="outline" className="w-full justify-start" asChild>
                <Link to="/dashboard">
                  <UserIcon className="h-4 w-4 mr-2" />
                  Dashboard
                </Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default QRScanner;
