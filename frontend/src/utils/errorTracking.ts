// src/utils/errorTracking.ts
import environment from '@/config/environment';

// Optional Sentry integration - only loaded if available
let Sentry: any = null;
let Integrations: any = null;

// Try to load Sentry if available (optional dependency)
try {
  Sentry = require('@sentry/react');
  Integrations = require('@sentry/tracing').Integrations;
} catch (e) {
  // Sentry is optional, continue without it
}

class ErrorTracker {
  private initialized = false;

  initialize(): void {
    if (this.initialized) return;

    const config = environment.get();
    
    if (config.external.sentryDsn && config.environment !== 'development' && Sentry) {
      try {
        Sentry.init({
          dsn: config.external.sentryDsn,
          environment: config.environment,
          integrations: Integrations ? [
            new Integrations.BrowserTracing(),
          ] : [],
          tracesSampleRate: config.environment === 'production' ? 0.1 : 1.0,
          beforeSend: (event: any) => {
            // Filter out known non-critical errors
            if (event.exception) {
              const error = event.exception.values?.[0];
              if (error?.type === 'ChunkLoadError') {
                // These are usually from users with cached old versions
                return null;
              }
            }
            return event;
          },
        });

        this.initialized = true;
        console.log('Error tracking initialized');
      } catch (error) {
        console.warn('Failed to initialize error tracking:', error);
      }
    }
  }

  captureException(error: Error, context?: any): void {
    if (this.initialized && Sentry) {
      Sentry.captureException(error, { extra: context });
    } else {
      console.error('Untracked error:', error, context);
    }
  }

  captureMessage(message: string, level: 'info' | 'warning' | 'error' = 'info'): void {
    if (this.initialized && Sentry) {
      Sentry.captureMessage(message, level);
    } else {
      console.log(`[${level.toUpperCase()}] ${message}`);
    }
  }

  setUser(user: { id: string; email?: string }): void {
    if (this.initialized && Sentry) {
      Sentry.setUser(user);
    }
  }

  addBreadcrumb(message: string, category: string, level: 'info' | 'warning' | 'error' = 'info'): void {
    if (this.initialized && Sentry) {
      Sentry.addBreadcrumb({
        message,
        category,
        level,
        timestamp: Date.now(),
      });
    }
  }
}

export const errorTracker = new ErrorTracker();

// Global error handlers
if (typeof window !== 'undefined') {
  window.addEventListener('error', (event) => {
    errorTracker.captureException(new Error(event.message), {
      filename: event.filename,
      lineno: event.lineno,
      colno: event.colno,
    });
  });

  window.addEventListener('unhandledrejection', (event) => {
    errorTracker.captureException(new Error(String(event.reason)), {
      type: 'unhandledrejection',
    });
  });
}

export default errorTracker;
