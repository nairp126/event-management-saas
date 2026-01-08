// src/config/environment.ts - Environment configuration helper
export interface EnvironmentConfig {
  apiUrl: string;
  wsUrl: string;
  environment: 'development' | 'staging' | 'production';
  cognito: {
    region: string;
    userPoolId: string;
    userPoolClientId: string;
  };
  features: {
    analytics: boolean;
    offlineMode: boolean;
    qrScanner: boolean;
  };
  external: {
    googleMapsApiKey?: string;
    stripePublishableKey?: string;
    sentryDsn?: string;
    gaTrackingId?: string;
  };
  security: {
    enableSSL: boolean;
    secureCookies: boolean;
  };
}

class Environment {
  private config: EnvironmentConfig;

  constructor() {
    this.config = {
      apiUrl: process.env.REACT_APP_API_URL || 'http://localhost:8000/api/v1',
      wsUrl: process.env.REACT_APP_WS_URL || 'ws://localhost:8000/ws',
      environment: (process.env.REACT_APP_ENVIRONMENT as any) || 'development',
      cognito: {
        region: process.env.REACT_APP_AWS_REGION || 'us-east-1',
        userPoolId: process.env.REACT_APP_COGNITO_USER_POOL_ID || '',
        userPoolClientId: process.env.REACT_APP_COGNITO_USER_POOL_CLIENT_ID || '',
      },
      features: {
        analytics: process.env.REACT_APP_ENABLE_ANALYTICS === 'true',
        offlineMode: process.env.REACT_APP_ENABLE_OFFLINE_MODE === 'true',
        qrScanner: process.env.REACT_APP_ENABLE_QR_SCANNER === 'true',
      },
      external: {
        googleMapsApiKey: process.env.REACT_APP_GOOGLE_MAPS_API_KEY,
        stripePublishableKey: process.env.REACT_APP_STRIPE_PUBLISHABLE_KEY,
        sentryDsn: process.env.REACT_APP_SENTRY_DSN,
        gaTrackingId: process.env.REACT_APP_GA_TRACKING_ID,
      },
      security: {
        enableSSL: process.env.REACT_APP_ENABLE_SSL === 'true',
        secureCookies: process.env.REACT_APP_SECURE_COOKIES === 'true',
      },
    };

    this.validate();
  }

  private validate(): void {
    const required = [
      'REACT_APP_API_URL',
      'REACT_APP_COGNITO_USER_POOL_ID', 
      'REACT_APP_COGNITO_USER_POOL_CLIENT_ID'
    ];

    const missing = required.filter(key => !process.env[key]);
    
    if (missing.length > 0) {
      console.error('Missing required environment variables:', missing);
      if (this.isProduction()) {
        throw new Error(`Missing required environment variables: ${missing.join(', ')}`);
      }
    }
  }

  get(): EnvironmentConfig {
    return this.config;
  }

  isDevelopment(): boolean {
    return this.config.environment === 'development';
  }

  isStaging(): boolean {
    return this.config.environment === 'staging';
  }

  isProduction(): boolean {
    return this.config.environment === 'production';
  }

  getApiUrl(): string {
    return this.config.apiUrl;
  }

  getCognitoConfig() {
    return this.config.cognito;
  }

  isFeatureEnabled(feature: keyof EnvironmentConfig['features']): boolean {
    return this.config.features[feature];
  }
}

export const environment = new Environment();
export default environment;
