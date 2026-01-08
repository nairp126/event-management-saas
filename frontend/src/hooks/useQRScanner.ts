// src/hooks/useQRScanner.ts
import { useState, useCallback } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { eventService } from "@/services/eventService";
import { QRScanResult, Attendee, Event } from "@/types";
import { showToast } from "@/components/ui/Toast";

interface ScanResult {
  success: boolean;
  attendee?: Attendee;
  event?: Event;
  message: string;
}

export const useQRScanner = () => {
  const [isScanning, setIsScanning] = useState(false);
  const [lastScan, setLastScan] = useState<QRScanResult | null>(null);
  const queryClient = useQueryClient();

  const validateMutation = useMutation({
    mutationFn: (qrData: string) => eventService.validateQRCode(qrData),
  });

  const scanMutation = useMutation({
    mutationFn: ({ qrData, location }: { qrData: string; location?: string }) =>
      eventService.scanQRCode(qrData, location),
    onSuccess: (result) => {
      if (result.attendee?.event_id) {
        // Invalidate attendee data for the event
        queryClient.invalidateQueries({
          queryKey: ["events", result.attendee.event_id, "attendees"],
        });
      }
    },
  });

  const handleScan = useCallback(
    async (qrData: string, location?: string): Promise<ScanResult> => {
      try {
        setLastScan({ text: qrData, timestamp: Date.now() });

        // First validate the QR code
        const validation = await validateMutation.mutateAsync(qrData);

        if (!validation.valid) {
          showToast.error(validation.message);
          return {
            success: false,
            message: validation.message,
          };
        }

        // If valid, proceed with scanning (check-in)
        const scanResult = await scanMutation.mutateAsync({ qrData, location });

        if (scanResult.success) {
          showToast.success(scanResult.message);
          return {
            success: true,
            attendee: scanResult.attendee,
            message: scanResult.message,
          };
        } else {
          showToast.error(scanResult.message);
          return {
            success: false,
            message: scanResult.message,
          };
        }
      } catch (error: unknown) {
        const err = error as { response?: { data?: { message?: string } } };
        const errorMessage = err?.response?.data?.message || "Scan failed";
        showToast.error(errorMessage);
        return {
          success: false,
          message: errorMessage,
        };
      }
    },
    [validateMutation, scanMutation]
  );

  return {
    isScanning,
    setIsScanning,
    lastScan,
    handleScan,
    isValidating: validateMutation.isPending,
    isProcessingScan: scanMutation.isPending,
  };
};
