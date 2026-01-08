// src/utils/performance.ts
import { getCLS, getFID, getFCP, getLCP, getTTFB } from 'web-vitals';

export interface PerformanceMetrics {
  cls: number;
  fid: number;
  fcp: number;
  lcp: number;
  ttfb: number;
}

// Extend Window interface for gtag
declare global {
  interface Window {
    gtag?: (...args: any[]) => void;
  }
}

class PerformanceMonitor {
  private metrics: Partial<PerformanceMetrics> = {};
  private callbacks: ((metrics: PerformanceMetrics) => void)[] = [];

  constructor() {
    this.initializeMetrics();
  }

  private initializeMetrics(): void {
    getCLS((metric) => {
      this.metrics.cls = metric.value;
      this.checkComplete();
    });

    getFID((metric) => {
      this.metrics.fid = metric.value;
      this.checkComplete();
    });

    getFCP((metric) => {
      this.metrics.fcp = metric.value;
      this.checkComplete();
    });

    getLCP((metric) => {
      this.metrics.lcp = metric.value;
      this.checkComplete();
    });

    getTTFB((metric) => {
      this.metrics.ttfb = metric.value;
      this.checkComplete();
    });
  }

  private checkComplete(): void {
    const required = ['cls', 'fid', 'fcp', 'lcp', 'ttfb'] as const;
    const hasAllMetrics = required.every(key => this.metrics[key] !== undefined);

    if (hasAllMetrics) {
      const completeMetrics = this.metrics as PerformanceMetrics;
      this.callbacks.forEach(callback => callback(completeMetrics));
      
      // Send to analytics if enabled
      this.sendToAnalytics(completeMetrics);
    }
  }

  private sendToAnalytics(metrics: PerformanceMetrics): void {
    // Send to Google Analytics
    if (window.gtag && process.env.REACT_APP_GA_TRACKING_ID) {
      Object.entries(metrics).forEach(([name, value]) => {
        window.gtag!('event', name.toUpperCase(), {
          event_category: 'Web Vitals',
          value: Math.round(value),
          non_interaction: true,
        });
      });
    }

    // Log to console in development
    if (process.env.NODE_ENV === 'development') {
      console.log('Performance Metrics:', metrics);
    }

    // Send to custom analytics endpoint
    if (process.env.REACT_APP_API_URL) {
      fetch(`${process.env.REACT_APP_API_URL}/analytics/performance`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          metrics,
          timestamp: Date.now(),
          url: window.location.href,
          userAgent: navigator.userAgent,
        }),
      }).catch(err => console.warn('Failed to send performance metrics:', err));
    }
  }

  onMetricsReady(callback: (metrics: PerformanceMetrics) => void): void {
    this.callbacks.push(callback);
  }
}

export const performanceMonitor = new PerformanceMonitor();

// Initialize performance monitoring
export const initializePerformanceMonitoring = () => {
  performanceMonitor.onMetricsReady((metrics) => {
    console.log('Web Vitals collected:', metrics);
  });
};
