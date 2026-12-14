/// <reference types="vite/client" />
import type {
  MaxColorScheme,
  MaxInitDataUnsafe,
  MaxPlatform,
} from '@/shared/sdk/types';

declare global {
  interface Window {
    WebApp?: MaxWebApp;
  }

  interface MaxWebApp {
    ready: () => void;
    expand?: () => void;
    close?: () => void;
    HapticFeedback?: {
      impactOccurred: (style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft') => void;
      notificationOccurred: (type: 'error' | 'success' | 'warning') => void;
      selectionChanged: () => void;
    };
    initData?: string;
    initDataUnsafe?: MaxInitDataUnsafe;
    colorScheme?: MaxColorScheme;
    platform?: MaxPlatform;
    version?: string;
    isVersionAtLeast?: (v: string) => boolean;
    onEvent?: (eventType: string, callback: (...args: unknown[]) => void) => void;
    offEvent?: (eventType: string, callback: (...args: unknown[]) => void) => void;
    setHeaderColor?: (color: string) => void;
    setBackgroundColor?: (color: string) => void;
    setBottomBarColor?: (color: string) => void;
    enableClosingConfirmation?: (enabled: boolean) => void;
    MainButton?: Record<string, unknown>;
  }
}

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  readonly VITE_MAX_WEBAPP_JS?: string;
  readonly VITE_DEMO_MODE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

export {};