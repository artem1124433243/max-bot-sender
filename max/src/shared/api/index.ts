import { getInitData } from '@/shared/sdk';
import { ApiClient } from '@/shared/api/client';
import { createValidateService } from './validate';

const BASE_URL = import.meta.env.VITE_RUNS_API_URL?.trim() || '/api/v1';

let unauthorizedHandler: (() => void) | null = null;

const client = new ApiClient({
  baseUrl: BASE_URL,
  timeout: 15000,
  getInitData: () => getInitData(),
  onUnauthorized: () => {
    unauthorizedHandler?.();
  },
});

export const api = {
  client,
  validate: createValidateService(client),
  onUnauthorized(handler: () => void): () => void {
    unauthorizedHandler = handler;
    return () => {
      if (unauthorizedHandler === handler) unauthorizedHandler = null;
    };
  },
};

export type { ApiErrorStatus } from '@/shared/api/client';
export type { ValidateResponse } from './types';
